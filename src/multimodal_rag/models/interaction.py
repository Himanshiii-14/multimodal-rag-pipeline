from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RetrievedChunk:
    chunk_id: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    score: float | None = None


@dataclass
class InteractionRecord:
    """Logged record for every ask() call."""

    id: str
    question: str
    answer: str
    retrieved_chunks: list[RetrievedChunk]
    prompt_version: str
    created_at: str = field(default_factory=utc_now_iso)
    evaluation: dict[str, Any] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        question: str,
        answer: str,
        retrieved_chunks: list[RetrievedChunk],
        prompt_version: str = "v1",
        evaluation: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "InteractionRecord":
        return cls(
            id=str(uuid4()),
            question=question,
            answer=answer,
            retrieved_chunks=retrieved_chunks,
            prompt_version=prompt_version,
            evaluation=evaluation,
            metadata=metadata or {},
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["retrieved_chunks"] = [asdict(chunk) for chunk in self.retrieved_chunks]
        return data


@dataclass
class UserFeedback:
    """User-provided rating for a specific interaction."""

    id: str
    interaction_id: str
    rating: int
    comment: str = ""
    created_at: str = field(default_factory=utc_now_iso)

    @classmethod
    def create(
        cls,
        interaction_id: str,
        rating: int,
        comment: str = "",
    ) -> "UserFeedback":
        return cls(
            id=str(uuid4()),
            interaction_id=interaction_id,
            rating=rating,
            comment=comment,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
