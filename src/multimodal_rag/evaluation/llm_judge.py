import json
import re
from dataclasses import asdict

from langchain_ollama import ChatOllama

from multimodal_rag.config import Settings
from multimodal_rag.models.query_result import EvaluationResult

JUDGE_PROMPT = """You are evaluating a RAG interaction.

Analyze the user's question (prompt), the retrieved context, and the generated answer.

Return ONLY valid JSON with this exact schema:
{{
  "prompt_quality_score": <float 0-10>,
  "answer_quality_score": <float 0-10>,
  "faithfulness_score": <float 0-10>,
  "prompt_feedback": "<short explanation of whether the question/prompt was clear and answerable>",
  "answer_feedback": "<short explanation of answer quality and grounding in context>"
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
        prompt = JUDGE_PROMPT.format(
            question=question,
            answer=answer,
            context=context,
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

        return json.loads(text)
