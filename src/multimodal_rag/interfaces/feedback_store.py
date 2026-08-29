from typing import Protocol

from multimodal_rag.models.interaction import UserFeedback


class FeedbackStore(Protocol):
    """Persist user feedback for interactions."""

    def save(self, feedback: UserFeedback) -> UserFeedback:
        ...

    def get_for_interaction(self, interaction_id: str) -> list[UserFeedback]:
        ...

    def list_all(self) -> list[UserFeedback]:
        ...
