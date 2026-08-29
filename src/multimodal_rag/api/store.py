import json
import threading
from collections import defaultdict
from pathlib import Path
from typing import Any

from multimodal_rag.api.entities import (
    new_chat,
    new_document,
    new_message,
    new_project,
)
from multimodal_rag.config import Settings
from multimodal_rag.evaluation.json_store import JsonInteractionStore
from multimodal_rag.feedback.json_store import JsonFeedbackStore
from multimodal_rag.logging_config import get_logger, log_step
from multimodal_rag.pipeline.ingestion import IngestionPipeline
from multimodal_rag.pipeline.query import QueryPipeline
from multimodal_rag.retrieval.chroma_store import ChromaVectorStore

logger = get_logger("multimodal_rag.agent")


class AppStore:
    """JSON-backed persistence for projects, documents, and chats."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self.data_dir = self.settings.resolve_path("data")
        self.projects_file = self.data_dir / "projects.json"
        self.documents_file = self.data_dir / "documents.json"
        self.chats_file = self.data_dir / "chats.json"
        self._lock = threading.Lock()
        self._ensure_files()

    def _ensure_files(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        for path in (self.projects_file, self.documents_file, self.chats_file):
            if not path.exists():
                path.write_text("[]", encoding="utf-8")

    def _read(self, path: Path) -> list[dict[str, Any]]:
        with open(path, encoding="utf-8") as file:
            return json.load(file)

    def _write(self, path: Path, data: list[dict[str, Any]]) -> None:
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)

    # Projects
    def list_projects(self) -> list[dict[str, Any]]:
        with self._lock:
            return self._read(self.projects_file)

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        return next((p for p in self.list_projects() if p["id"] == project_id), None)

    def create_project(self, name: str, description: str = "") -> dict[str, Any]:
        project = new_project(name, description)
        project_dir = self.settings.resolve_path(f"data/projects/{project['id']}")
        project_dir.mkdir(parents=True, exist_ok=True)
        (project_dir / "uploads").mkdir(exist_ok=True)

        with self._lock:
            projects = self._read(self.projects_file)
            projects.append(project)
            self._write(self.projects_file, projects)
        return project

    def update_project(self, project_id: str, **updates: Any) -> dict[str, Any] | None:
        with self._lock:
            projects = self._read(self.projects_file)
            for index, project in enumerate(projects):
                if project["id"] == project_id:
                    projects[index] = {**project, **updates}
                    self._write(self.projects_file, projects)
                    return projects[index]
        return None

    def update_project_settings(
        self,
        project_id: str,
        settings_updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        project = self.get_project(project_id)
        if not project:
            return None

        merged_settings = {**project.get("settings", {}), **settings_updates}
        return self.update_project(project_id, settings=merged_settings)

    # Documents
    def list_documents(self, project_id: str | None = None) -> list[dict[str, Any]]:
        docs = self._read(self.documents_file)
        if project_id:
            return [d for d in docs if d["project_id"] == project_id]
        return docs

    def get_document(self, document_id: str) -> dict[str, Any] | None:
        return next((d for d in self.list_documents() if d["id"] == document_id), None)

    def create_document(self, project_id: str, filename: str, file_path: str) -> dict[str, Any]:
        document = new_document(project_id, filename, file_path)
        with self._lock:
            documents = self._read(self.documents_file)
            documents.append(document)
            self._write(self.documents_file, documents)
        return document

    def update_document(self, document_id: str, **updates: Any) -> dict[str, Any] | None:
        with self._lock:
            documents = self._read(self.documents_file)
            for index, document in enumerate(documents):
                if document["id"] == document_id:
                    documents[index] = {**document, **updates}
                    self._write(self.documents_file, documents)
                    return documents[index]
        return None

    def update_document_step(
        self,
        document_id: str,
        step: str,
        status: str,
        data: dict | None = None,
    ) -> None:
        document = self.get_document(document_id)
        if not document:
            return

        steps = document.get("steps", {})
        steps[step] = {"status": status, "data": data or {}}

        overall_status = document.get("status", "queued")
        if status == "failed":
            overall_status = "failed"
        elif step == "view_chunks" and status == "completed":
            overall_status = "completed"
        elif status == "running" and step != "queued":
            overall_status = "processing"

        self.update_document(
            document_id,
            steps=steps,
            current_step=step,
            status=overall_status,
        )

    def get_queued_documents(self, project_id: str) -> list[dict[str, Any]]:
        return [
            document
            for document in self.list_documents(project_id)
            if document.get("status") == "queued"
        ]

    def refresh_queue_positions(self, project_id: str) -> None:
        queued = sorted(
            self.get_queued_documents(project_id),
            key=lambda item: item.get("created_at", ""),
        )
        for index, document in enumerate(queued, start=1):
            steps = document.get("steps", {})
            steps["queued"] = {
                "status": "running",
                "data": {"position": index, "message": f"Waiting in queue (position {index})"},
            }
            self.update_document(document_id=document["id"], steps=steps, status="queued")

    # Chats
    def list_chats(self, project_id: str) -> list[dict[str, Any]]:
        return [c for c in self._read(self.chats_file) if c["project_id"] == project_id]

    def get_chat(self, chat_id: str) -> dict[str, Any] | None:
        return next((c for c in self._read(self.chats_file) if c["id"] == chat_id), None)

    def create_chat(self, project_id: str, title: str = "New conversation") -> dict[str, Any]:
        chat = new_chat(project_id, title)
        with self._lock:
            chats = self._read(self.chats_file)
            chats.append(chat)
            self._write(self.chats_file, chats)
        return chat

    def append_message(self, chat_id: str, message: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            chats = self._read(self.chats_file)
            for index, chat in enumerate(chats):
                if chat["id"] == chat_id:
                    chat["messages"].append(message)
                    if len(chat["messages"]) == 1 and message["role"] == "user":
                        chat["title"] = message["content"][:60]
                    chats[index] = chat
                    self._write(self.chats_file, chats)
                    return chat
        return None

    def list_project_prompt_feedback(self, project_id: str) -> list[dict[str, Any]]:
        """Combine interactions and human feedback for a project's chats."""
        interaction_ids: set[str] = set()
        for chat in self.list_chats(project_id):
            for message in chat.get("messages", []):
                if message.get("role") == "assistant" and message.get("interaction_id"):
                    interaction_ids.add(message["interaction_id"])

        interaction_store = JsonInteractionStore(self.settings)
        feedback_store = JsonFeedbackStore(self.settings)

        feedback_by_interaction: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for feedback in feedback_store.list_all():
            feedback_by_interaction[feedback.interaction_id].append(feedback.to_dict())

        records: list[dict[str, Any]] = []
        for interaction in interaction_store.list_all():
            if interaction.id not in interaction_ids:
                continue
            records.append(
                {
                    "interaction_id": interaction.id,
                    "question": interaction.question,
                    "answer": interaction.answer,
                    "created_at": interaction.created_at,
                    "prompt_version": interaction.prompt_version,
                    "ai_evaluation": interaction.evaluation,
                    "human_feedback": feedback_by_interaction.get(interaction.id, []),
                }
            )

        records.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        return records


class IngestionRunner:
    """Process documents one at a time per project with a real queue."""

    def __init__(self, store: AppStore, settings: Settings | None = None):
        self.store = store
        self.settings = settings or Settings()
        self._queue_lock = threading.Lock()
        self._active_projects: set[str] = set()

    def enqueue(self, document_id: str) -> None:
        document = self.store.get_document(document_id)
        if not document:
            return

        project_id = document["project_id"]
        self.store.update_document_step(document_id, "upload", "completed")
        self.store.update_document(document_id, status="queued", current_step="queued")

        queued_count = len(self.store.get_queued_documents(project_id))
        self.store.update_document_step(
            document_id,
            "queued",
            "running",
            {
                "position": queued_count,
                "message": "Waiting in queue" if queued_count > 1 else "Next up",
            },
        )
        self.store.refresh_queue_positions(project_id)
        self._start_next(project_id)

    def _start_next(self, project_id: str) -> None:
        with self._queue_lock:
            if project_id in self._active_projects:
                return

            queued = self.store.get_queued_documents(project_id)
            if not queued:
                return

            document = sorted(queued, key=lambda item: item.get("created_at", ""))[0]
            self._active_projects.add(project_id)

        thread = threading.Thread(
            target=self._run,
            args=(document["id"], project_id),
            daemon=True,
        )
        thread.start()

    def _run(self, document_id: str, project_id: str) -> None:
        document = self.store.get_document(document_id)
        if not document:
            self._finish_project(project_id)
            return

        project = self.store.get_project(project_id)
        if not project:
            self.store.update_document(document_id, status="failed", error="Project not found")
            self._finish_project(project_id)
            return

        project_dir = self.settings.resolve_path(f"data/projects/{project['id']}")
        export_path = project_dir / f"chunks_{document_id}.json"

        def on_progress(step: str, status: str, data: dict | None = None) -> None:
            if step == "upload":
                return
            if step == "queued" and status == "completed":
                return
            self.store.update_document_step(document_id, step, status, data)

        try:
            self.store.update_document_step(document_id, "queued", "completed")
            self.store.update_document(document_id, status="processing", error=None)

            pipeline = IngestionPipeline(settings=self.settings)
            _, exported_chunks = pipeline.run(
                pdf_path=document["file_path"],
                persist_directory=project["persist_directory"],
                export_path=str(export_path),
                on_progress=on_progress,
                document_metadata={
                    "document_id": document_id,
                    "source_filename": document["filename"],
                },
            )

            ui_chunks = self._format_chunks_for_ui(exported_chunks)
            self.store.update_document(document_id, chunks=ui_chunks, status="completed")
        except Exception as exc:
            current = self.store.get_document(document_id)
            step = current["current_step"] if current else "partitioning"
            self.store.update_document_step(document_id, step, "failed", {"error": str(exc)})
            self.store.update_document(document_id, status="failed", error=str(exc))
        finally:
            self._finish_project(project_id)

    def _finish_project(self, project_id: str) -> None:
        with self._queue_lock:
            self._active_projects.discard(project_id)
        self.store.refresh_queue_positions(project_id)
        self._start_next(project_id)

    def _format_chunks_for_ui(self, chunks: list[dict]) -> list[dict]:
        formatted = []
        for chunk in chunks:
            original = chunk.get("metadata", {}).get("original_content", {})
            content_types = chunk.get("metadata", {}).get("content_types", ["text"])
            primary_type = "text"
            if "image" in content_types:
                primary_type = "image"
            elif "table" in content_types:
                primary_type = "table"

            formatted.append(
                {
                    "id": chunk.get("chunk_id"),
                    "type": primary_type,
                    "types": content_types,
                    "char_count": len(chunk.get("enhanced_content", "")),
                    "preview": chunk.get("enhanced_content", "")[:280],
                    "summary": chunk.get("enhanced_content", ""),
                    "original_text": original.get("raw_text", ""),
                    "tables_html": original.get("tables_html", []),
                    "images_base64": original.get("images_base64", []),
                    "source_filename": chunk.get("metadata", {}).get("source_filename"),
                }
            )
        return formatted


class AgentService:
    """Query pipeline bound to a project's vector store."""

    def __init__(self, store: AppStore, settings: Settings | None = None):
        self.store = store
        self.settings = settings or Settings()

    def ask(
        self,
        project_id: str,
        chat_id: str,
        question: str,
        run_evaluation: bool | None = None,
    ) -> dict[str, Any]:
        project = self.store.get_project(project_id)
        if not project:
            raise ValueError("Project not found")

        chat = self.store.get_chat(chat_id)
        if not chat or chat["project_id"] != project_id:
            raise ValueError("Chat not found")

        project_settings = project.get("settings", {})
        retrieval_k = project_settings.get("retrieval_k", self.settings.retrieval_k)
        if run_evaluation is None:
            run_evaluation = project_settings.get("run_evaluation", True)

        logger.info(
            "Agent ask project=%s chat=%s k=%s evaluate=%s store=%s",
            project_id,
            chat_id,
            retrieval_k,
            run_evaluation,
            project["persist_directory"],
        )

        with log_step(logger, "load vector store", path=project["persist_directory"]):
            vector_store = ChromaVectorStore.load(
                persist_directory=project["persist_directory"],
                settings=self.settings,
            )
        query_pipeline = QueryPipeline(vector_store=vector_store, settings=self.settings)

        self.store.append_message(chat_id, new_message("user", question))
        result = query_pipeline.ask(
            question,
            k=retrieval_k,
            run_evaluation=run_evaluation,
        )

        assistant_message = new_message(
            "assistant",
            result.answer,
            interaction_id=result.interaction_id,
            evaluation=result.evaluation.__dict__ if result.evaluation else None,
            retrieved_chunks=result.retrieved_chunks,
        )
        self.store.append_message(chat_id, assistant_message)
        logger.info("Agent ask complete interaction=%s", result.interaction_id)

        return {
            "answer": result.answer,
            "interaction_id": result.interaction_id,
            "evaluation": result.evaluation.__dict__ if result.evaluation else None,
            "retrieved_chunks": result.retrieved_chunks,
            "message": assistant_message,
        }

    def submit_feedback(
        self,
        project_id: str,
        interaction_id: str,
        rating: int,
        comment: str = "",
    ) -> dict[str, Any]:
        project = self.store.get_project(project_id)
        if not project:
            raise ValueError("Project not found")

        vector_store = ChromaVectorStore.load(
            persist_directory=project["persist_directory"],
            settings=self.settings,
        )
        query_pipeline = QueryPipeline(vector_store=vector_store, settings=self.settings)
        feedback = query_pipeline.submit_feedback(interaction_id, rating, comment)
        return feedback.to_dict()
