from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


PIPELINE_STEPS = [
    "upload",
    "queued",
    "partitioning",
    "chunking",
    "summarisation",
    "vectorization",
    "view_chunks",
]


def default_step_status() -> dict[str, dict[str, Any]]:
    return {
        step: {"status": "pending", "data": {}}
        for step in PIPELINE_STEPS
    }


def new_project(name: str, description: str = "") -> dict[str, Any]:
    project_id = str(uuid4())
    return {
        "id": project_id,
        "name": name,
        "description": description,
        "persist_directory": f"data/projects/{project_id}/chroma_db",
        "settings": {
            "retrieval_k": 3,
            "run_evaluation": True,
            "answer_mode": "rag",
        },
        "created_at": utc_now_iso(),
    }


def new_document(project_id: str, filename: str, file_path: str) -> dict[str, Any]:
    return {
        "id": str(uuid4()),
        "project_id": project_id,
        "filename": filename,
        "file_path": file_path,
        "status": "queued",
        "current_step": "upload",
        "steps": default_step_status(),
        "chunks": [],
        "error": None,
        "created_at": utc_now_iso(),
    }


def new_chat(project_id: str, title: str = "New conversation") -> dict[str, Any]:
    return {
        "id": str(uuid4()),
        "project_id": project_id,
        "title": title,
        "messages": [],
        "created_at": utc_now_iso(),
    }


def new_message(role: str, content: str, **extra: Any) -> dict[str, Any]:
    return {
        "id": str(uuid4()),
        "role": role,
        "content": content,
        "created_at": utc_now_iso(),
        **extra,
    }
