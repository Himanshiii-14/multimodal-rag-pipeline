from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class GuardrailResult:
    """Outcome of checking a user question against one or more guardrails."""

    allowed: bool
    rule_name: str
    reason: str = ""
    rewritten_question: str | None = None
    details: dict = field(default_factory=dict)


class Guardrail(Protocol):
    """Strategy for validating user questions before retrieval/generation."""

    name: str

    def check(self, question: str) -> GuardrailResult:
        ...
