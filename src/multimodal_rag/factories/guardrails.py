from multimodal_rag.config import Settings
from multimodal_rag.guardrails.rules import (
    CompositeGuardrail,
    PromptInjectionGuardrail,
    SafetyGuardrail,
    TopicGuardrail,
)
from multimodal_rag.interfaces.guardrail import Guardrail


class GuardrailFactory:
    """Factory for building the active guardrail chain from settings."""

    AVAILABLE = {
        "topic": TopicGuardrail,
        "safety": SafetyGuardrail,
        "prompt_injection": PromptInjectionGuardrail,
    }

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()

    def create(self, enabled: list[str] | None = None) -> Guardrail:
        names = enabled or self.settings.guardrail_rules
        rules = []
        for name in names:
            cls = self.AVAILABLE.get(name)
            if cls is None:
                raise ValueError(
                    f"Unknown guardrail '{name}'. Available: {sorted(self.AVAILABLE)}"
                )
            rules.append(cls())
        return CompositeGuardrail(rules)
