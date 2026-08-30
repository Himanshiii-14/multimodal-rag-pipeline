from dataclasses import dataclass, field
from typing import Any


@dataclass
class EvaluationResult:
    """Automatic LLM-as-judge evaluation of a prompt and answer."""

    prompt_quality_score: float
    answer_quality_score: float
    faithfulness_score: float
    prompt_feedback: str
    answer_feedback: str
    raw_response: str = ""


@dataclass
class AskResult:
    """Result returned by the ask() query path."""

    question: str
    answer: str
    interaction_id: str
    retrieved_chunks: list[dict[str, Any]] = field(default_factory=list)
    evaluation: EvaluationResult | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    blocked: bool = False
    guardrail: dict[str, Any] | None = None
    jd_match: dict[str, Any] | None = None
