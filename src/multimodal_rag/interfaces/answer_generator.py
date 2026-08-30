from typing import Protocol


class AnswerGenerator(Protocol):
    """Generate an answer from a question and retrieved context."""

    def generate(self, question: str, context: str, today: str | None = None) -> str:
        ...
