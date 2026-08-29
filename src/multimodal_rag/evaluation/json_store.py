import json

from multimodal_rag.config import Settings
from multimodal_rag.models.interaction import InteractionRecord, RetrievedChunk


class JsonInteractionStore:
    """JSON-backed store for ask() interaction logs."""

    def __init__(self, settings: Settings | None = None, file_path: str | None = None):
        self.settings = settings or Settings()
        self.file_path = self.settings.resolve_path(
            file_path or self.settings.interactions_path
        )
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def save(self, interaction: InteractionRecord) -> InteractionRecord:
        records = self.list_all()
        records.append(interaction)
        self._write(records)
        return interaction

    def get(self, interaction_id: str) -> InteractionRecord | None:
        for record in self.list_all():
            if record.id == interaction_id:
                return record
        return None

    def list_all(self) -> list[InteractionRecord]:
        if not self.file_path.exists():
            return []

        with open(self.file_path, encoding="utf-8") as file:
            data = json.load(file)

        return [self._from_dict(item) for item in data]

    def _write(self, records: list[InteractionRecord]) -> None:
        payload = [record.to_dict() for record in records]
        with open(self.file_path, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, ensure_ascii=False)

    def _from_dict(self, data: dict) -> InteractionRecord:
        chunks = [
            RetrievedChunk(
                chunk_id=chunk["chunk_id"],
                content=chunk["content"],
                metadata=chunk.get("metadata", {}),
                score=chunk.get("score"),
            )
            for chunk in data.get("retrieved_chunks", [])
        ]
        return InteractionRecord(
            id=data["id"],
            question=data["question"],
            answer=data["answer"],
            retrieved_chunks=chunks,
            prompt_version=data.get("prompt_version", "v1"),
            created_at=data.get("created_at", ""),
            evaluation=data.get("evaluation"),
            metadata=data.get("metadata", {}),
        )
