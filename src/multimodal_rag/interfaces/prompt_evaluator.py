from typing import Protocol

from multimodal_rag.models.query_result import EvaluationResult


class PromptEvaluator(Protocol):
    """Evaluate prompt quality and answer quality."""

    def evaluate(
        self,
        question: str,
        answer: str,
        context: str,
    ) -> EvaluationResult:
        ...
