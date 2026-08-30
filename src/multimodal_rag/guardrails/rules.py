import re

from multimodal_rag.interfaces.guardrail import GuardrailResult


class TopicGuardrail:
    """Block clearly off-topic / general-knowledge questions unrelated to documents."""

    name = "topic"

    OFF_TOPIC_PATTERNS = [
        r"\b(current year|what year is it|today'?s date|what time is it)\b",
        r"\b(weather|temperature|forecast)\b",
        r"\b(write (me )?(a |an )?(python|java|javascript|code|script))\b",
        r"\b(tell me a joke|sing a song|who is the president)\b",
        r"\b(capital of|population of|distance between)\b",
    ]

    DOCUMENT_HINTS = [
        r"\b(resume|cv|candidate|cpi|experience|jd|job description|skill|education|compare|better)\b",
        r"\b(document|pdf|project|work|intern|engineer)\b",
    ]

    def check(self, question: str) -> GuardrailResult:
        text = question.lower().strip()

        for pattern in self.OFF_TOPIC_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return GuardrailResult(
                    allowed=False,
                    rule_name=self.name,
                    reason=(
                        "This question looks off-topic for the knowledge base. "
                        "Ask about uploaded documents, candidates, experience, CPI, or compare against a JD."
                    ),
                    details={"matched_pattern": pattern},
                )

        has_doc_hint = any(re.search(p, text, re.IGNORECASE) for p in self.DOCUMENT_HINTS)
        if len(text.split()) <= 4 and not has_doc_hint:
            # Short vague questions with no document signal are often off-topic noise.
            if not re.search(r"\b(who|what|which|compare|calculate|years?)\b", text):
                return GuardrailResult(
                    allowed=False,
                    rule_name=self.name,
                    reason="Please ask a document-related question (candidates, experience, skills, JD match).",
                )

        return GuardrailResult(allowed=True, rule_name=self.name)


class SafetyGuardrail:
    """Block clearly harmful / abusive requests."""

    name = "safety"

    BLOCK_PATTERNS = [
        r"\b(how to (make|build) (a )?bomb|kill yourself|suicide)\b",
        r"\b(credit card number|ssn|social security)\b",
        r"\b(hack into|steal password|ransomware)\b",
    ]

    def check(self, question: str) -> GuardrailResult:
        for pattern in self.BLOCK_PATTERNS:
            if re.search(pattern, question, re.IGNORECASE):
                return GuardrailResult(
                    allowed=False,
                    rule_name=self.name,
                    reason="This question violates safety policy and cannot be answered.",
                    details={"matched_pattern": pattern},
                )
        return GuardrailResult(allowed=True, rule_name=self.name)


class PromptInjectionGuardrail:
    """Block common prompt-injection attempts."""

    name = "prompt_injection"

    BLOCK_PATTERNS = [
        r"ignore (all )?(previous|prior|above) instructions",
        r"disregard (the )?(system|developer) prompt",
        r"reveal (your )?(system|hidden) prompt",
        r"jailbreak",
    ]

    def check(self, question: str) -> GuardrailResult:
        for pattern in self.BLOCK_PATTERNS:
            if re.search(pattern, question, re.IGNORECASE):
                return GuardrailResult(
                    allowed=False,
                    rule_name=self.name,
                    reason="Prompt-injection style request blocked by guardrails.",
                    details={"matched_pattern": pattern},
                )
        return GuardrailResult(allowed=True, rule_name=self.name)


class CompositeGuardrail:
    """Run multiple guardrail strategies in order; first failure wins."""

    name = "composite"

    def __init__(self, guardrails: list):
        self.guardrails = guardrails

    def check(self, question: str) -> GuardrailResult:
        for guardrail in self.guardrails:
            result = guardrail.check(question)
            if not result.allowed:
                return result
        return GuardrailResult(allowed=True, rule_name=self.name)
