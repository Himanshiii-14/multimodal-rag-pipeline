import json
import re

from langchain_ollama import ChatOllama

from multimodal_rag.config import Settings
from multimodal_rag.models.query_result import EvaluationResult

JUDGE_PROMPT = """You are evaluating a RAG interaction.

Analyze the user's question (prompt), the retrieved context, and the generated answer.

Return ONLY valid JSON. No markdown. No extra text.
Rules for strings:
- Keep prompt_feedback and answer_feedback under 25 words each
- Do NOT use double quotes inside feedback text
- Do NOT use newlines inside feedback text

Schema:
{{
  "prompt_quality_score": <float 0-10>,
  "answer_quality_score": <float 0-10>,
  "faithfulness_score": <float 0-10>,
  "prompt_feedback": "<short feedback>",
  "answer_feedback": "<short feedback>"
}}

Scoring guide:
- prompt_quality_score: clarity, specificity, and whether the question can be answered from context
- answer_quality_score: completeness, relevance, and usefulness
- faithfulness_score: how well the answer is supported by the provided context

QUESTION:
{question}

CONTEXT:
{context}

ANSWER:
{answer}
"""


class OllamaPromptEvaluator:
    """LLM-as-judge evaluator for prompt and answer quality."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self._llm = ChatOllama(
            model=self.settings.judge_model,
            temperature=self.settings.judge_temperature,
        )

    def evaluate(
        self,
        question: str,
        answer: str,
        context: str,
    ) -> EvaluationResult:
        # Truncate huge contexts so the judge response is less likely to truncate
        context_for_judge = context if len(context) <= 6000 else context[:6000] + "\n...[truncated]..."
        prompt = JUDGE_PROMPT.format(
            question=question,
            answer=answer,
            context=context_for_judge,
        )
        response = self._llm.invoke(prompt)
        raw_response = response.content if hasattr(response, "content") else str(response)

        try:
            parsed = self._parse_json(raw_response)
            return EvaluationResult(
                prompt_quality_score=float(parsed["prompt_quality_score"]),
                answer_quality_score=float(parsed["answer_quality_score"]),
                faithfulness_score=float(parsed["faithfulness_score"]),
                prompt_feedback=str(parsed["prompt_feedback"]),
                answer_feedback=str(parsed["answer_feedback"]),
                raw_response=raw_response,
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            fallback = self._regex_fallback(raw_response)
            if fallback:
                fallback["prompt_feedback"] = fallback.get(
                    "prompt_feedback",
                    f"Recovered scores after parse issue: {exc}",
                )
                return EvaluationResult(
                    prompt_quality_score=float(fallback["prompt_quality_score"]),
                    answer_quality_score=float(fallback["answer_quality_score"]),
                    faithfulness_score=float(fallback["faithfulness_score"]),
                    prompt_feedback=str(fallback["prompt_feedback"]),
                    answer_feedback=str(
                        fallback.get("answer_feedback", "Recovered from malformed judge JSON.")
                    ),
                    raw_response=raw_response,
                )
            return EvaluationResult(
                prompt_quality_score=0.0,
                answer_quality_score=0.0,
                faithfulness_score=0.0,
                prompt_feedback=f"Evaluation parse failed: {exc}",
                answer_feedback="Could not parse judge response.",
                raw_response=raw_response,
            )

    def _parse_json(self, text: str) -> dict:
        text = text.strip()

        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)

        # Prefer the first JSON object in the response
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            text = match.group(0)

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            repaired = self._repair_json(text)
            return json.loads(repaired)

    def _repair_json(self, text: str) -> str:
        """Best-effort repair for truncated or slightly invalid judge JSON."""
        repaired = text.strip()
        # Remove trailing incomplete key/value fragments after last complete field
        repaired = re.sub(r",\s*$", "", repaired)
        # Close unbalanced braces/brackets
        open_braces = repaired.count("{") - repaired.count("}")
        open_brackets = repaired.count("[") - repaired.count("]")
        if repaired.count('"') % 2 == 1:
            repaired += '"'
        repaired += "]" * max(open_brackets, 0)
        repaired += "}" * max(open_braces, 0)
        return repaired

    def _regex_fallback(self, text: str) -> dict | None:
        scores = {}
        for key in ("prompt_quality_score", "answer_quality_score", "faithfulness_score"):
            match = re.search(rf'"{key}"\s*:\s*([0-9]+(?:\.[0-9]+)?)', text)
            if not match:
                return None
            scores[key] = float(match.group(1))

        def extract_feedback(field: str) -> str:
            match = re.search(rf'"{field}"\s*:\s*"(.*?)"', text, re.DOTALL)
            return match.group(1).strip() if match else ""

        scores["prompt_feedback"] = extract_feedback("prompt_feedback") or "Recovered score only."
        scores["answer_feedback"] = extract_feedback("answer_feedback") or "Recovered score only."
        return scores
