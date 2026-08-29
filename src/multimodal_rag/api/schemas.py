from typing import Any

from pydantic import BaseModel, Field


class CreateProjectRequest(BaseModel):
    name: str
    description: str = ""


class CreateChatRequest(BaseModel):
    title: str = "New conversation"


class AskRequest(BaseModel):
    question: str
    run_evaluation: bool = True


class FeedbackRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = ""


class UpdateProjectSettingsRequest(BaseModel):
    description: str | None = None
    retrieval_k: int | None = Field(default=None, ge=1, le=10)
    run_evaluation: bool | None = None


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str
    persist_directory: str
    created_at: str


class DocumentResponse(BaseModel):
    id: str
    project_id: str
    filename: str
    status: str
    current_step: str
    steps: dict[str, Any]
    chunks: list[dict[str, Any]]
    error: str | None
    created_at: str
