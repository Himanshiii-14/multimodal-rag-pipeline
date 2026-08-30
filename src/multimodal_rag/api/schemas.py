from pydantic import BaseModel, Field


class CreateProjectRequest(BaseModel):
    name: str
    description: str = ""


class CreateChatRequest(BaseModel):
    title: str = "New conversation"


class AskRequest(BaseModel):
    question: str
    run_evaluation: bool = True
    job_description: str | None = None


class FeedbackRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = ""


class UpdateProjectSettingsRequest(BaseModel):
    description: str | None = None
    retrieval_k: int | None = Field(default=None, ge=1, le=10)
    run_evaluation: bool | None = None
    answer_mode: str | None = Field(
        default=None,
        description="Project answer mode: 'rag' (embeddings) or 'llm' (full chunk context)",
        pattern="^(rag|llm)$",
    )


class RunEvalRequest(BaseModel):
    run_judge: bool = True
    k: int = Field(default=5, ge=1, le=10)
