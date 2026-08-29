import json
from pathlib import Path

from multimodal_rag.config import Settings
from multimodal_rag.models.interaction import UserFeedback


class JsonFeedbackStore:
    """JSON-backed store for user feedback on interactions."""

    def __init__(self, settings: Settings | None = None, file_path: str | None = None):
        self.settings = settings or Settings()
        self.file_path = self.settings.resolve_path(
            file_path or self.settings.feedback_path
        )
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def save(self, feedback: UserFeedback) -> UserFeedback:
        records = self.list_all()
        records.append(feedback)
        self._write(records)
        return feedback

    def get_for_interaction(self, interaction_id: str) -> list[UserFeedback]:
        return [
            record
            for record in self.list_all()
            if record.interaction_id == interaction_id
        ]

    def list_all(self) -> list[UserFeedback]:
        if not self.file_path.exists():
            return []

        with open(self.file_path, encoding="utf-8") as file:
            data = json.load(file)

        return [
            UserFeedback(
                id=item["id"],
                interaction_id=item["interaction_id"],
                rating=item["rating"],
                comment=item.get("comment", ""),
                created_at=item.get("created_at", ""),
            )
            for item in data
        ]

    def _write(self, records: list[UserFeedback]) -> None:
        payload = [record.to_dict() for record in records]
        with open(self.file_path, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, ensure_ascii=False)
