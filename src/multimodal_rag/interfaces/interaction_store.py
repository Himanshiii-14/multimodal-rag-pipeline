from typing import Protocol

from multimodal_rag.models.interaction import InteractionRecord


class InteractionStore(Protocol):
    """Persist and retrieve ask() interaction logs."""

    def save(self, interaction: InteractionRecord) -> InteractionRecord:
        ...

    def get(self, interaction_id: str) -> InteractionRecord | None:
        ...

    def list_all(self) -> list[InteractionRecord]:
        ...
