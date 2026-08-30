from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from multimodal_rag.api.schemas import (
    AskRequest,
    CreateChatRequest,
    CreateProjectRequest,
    FeedbackRequest,
    RunEvalRequest,
    UpdateProjectSettingsRequest,
)
from multimodal_rag.api.store import AgentService, AppStore, IngestionRunner
from multimodal_rag.config import Settings
from multimodal_rag.logging_config import get_logger, setup_logging
from multimodal_rag.ollama_models import check_required_models, missing_models

load_dotenv()

setup_logging()
logger = get_logger("multimodal_rag.api")

settings = Settings()
store = AppStore(settings)
ingestion_runner = IngestionRunner(store, settings)
agent_service = AgentService(store, settings)

app = FastAPI(title="Multimodal RAG Agent API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    models = check_required_models(settings)
    missing = [item.name for item in models if not item.available]
    return {
        "status": "ok" if not missing else "degraded",
        "models": [
            {"name": item.name, "available": item.available, "purpose": item.purpose}
            for item in models
        ],
        "missing_models": missing,
        "fix": "Run: ollama pull llama3.2" if missing else None,
    }


# Projects
@app.get("/api/projects")
def list_projects():
    return store.list_projects()


@app.post("/api/projects")
def create_project(payload: CreateProjectRequest):
    return store.create_project(payload.name, payload.description)


@app.get("/api/projects/{project_id}")
def get_project(project_id: str):
    project = store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@app.patch("/api/projects/{project_id}/settings")
def update_project_settings(project_id: str, payload: UpdateProjectSettingsRequest):
    project = store.update_project_settings(
        project_id,
        payload.model_dump(exclude_none=True),
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


# Documents
@app.get("/api/projects/{project_id}/documents")
def list_documents(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return store.list_documents(project_id)


@app.post("/api/projects/{project_id}/documents")
async def upload_document(
    project_id: str,
    file: UploadFile = File(...),
):
    project = store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    upload_dir = settings.resolve_path(f"data/projects/{project_id}/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_path = upload_dir / file.filename

    content = await file.read()
    saved_path.write_bytes(content)

    document = store.create_document(project_id, file.filename, str(saved_path))
    store.update_document_step(document["id"], "upload", "completed")
    ingestion_runner.enqueue(document["id"])
    return document


@app.get("/api/documents/{document_id}")
def get_document(document_id: str):
    document = store.get_document(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


# Chats
@app.get("/api/projects/{project_id}/chats")
def list_chats(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return store.list_chats(project_id)


@app.post("/api/projects/{project_id}/chats")
def create_chat(project_id: str, payload: CreateChatRequest):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return store.create_chat(project_id, payload.title)


@app.get("/api/chats/{chat_id}")
def get_chat(chat_id: str):
    chat = store.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


@app.post("/api/projects/{project_id}/chats/{chat_id}/ask")
def ask_question(project_id: str, chat_id: str, payload: AskRequest):
    logger.info(
        "HTTP ask project=%s chat=%s question=%r evaluate=%s",
        project_id,
        chat_id,
        payload.question,
        payload.run_evaluation,
    )
    missing = missing_models(settings)
    text_models = {settings.answer_model, settings.judge_model} if payload.run_evaluation else {settings.answer_model}
    if missing_text := [model for model in text_models if model in missing]:
        raise HTTPException(
            status_code=503,
            detail=(
                f"Ollama model not found: {', '.join(missing_text)}. "
                f"Install with: ollama pull {missing_text[0]}"
            ),
        )
    try:
        return agent_service.ask(
            project_id=project_id,
            chat_id=chat_id,
            question=payload.question,
            run_evaluation=payload.run_evaluation,
            job_description=payload.job_description,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        message = str(exc)
        if "not found" in message and "model" in message.lower():
            raise HTTPException(
                status_code=503,
                detail=f"{message}. Install with: ollama pull {settings.answer_model}",
            ) from exc
        raise HTTPException(status_code=500, detail=message) from exc


@app.get("/api/projects/{project_id}/feedback")
def list_project_feedback(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return store.list_project_prompt_feedback(project_id)


@app.get("/api/projects/{project_id}/insights")
def project_insights(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return store.project_quality_insights(project_id)


@app.post("/api/projects/{project_id}/evals/run")
def run_project_evals(project_id: str, payload: RunEvalRequest):
    try:
        return agent_service.run_evals(
            project_id=project_id,
            run_judge=payload.run_judge,
            k=payload.k,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/projects/{project_id}/interactions/{interaction_id}/feedback")
def submit_feedback(project_id: str, interaction_id: str, payload: FeedbackRequest):
    try:
        return agent_service.submit_feedback(
            project_id=project_id,
            interaction_id=interaction_id,
            rating=payload.rating,
            comment=payload.comment,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def run_server() -> None:
    import uvicorn

    uvicorn.run(
        "multimodal_rag.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )


if __name__ == "__main__":
    run_server()
