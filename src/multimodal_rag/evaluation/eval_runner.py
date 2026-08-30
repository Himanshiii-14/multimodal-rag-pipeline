"""Offline eval harness for prompt / RAG quality monitoring."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from multimodal_rag.config import Settings
from multimodal_rag.evaluation.llm_judge import OllamaPromptEvaluator
from multimodal_rag.pipeline.query import QueryPipeline
from multimodal_rag.retrieval.chroma_store import ChromaVectorStore


@dataclass
class EvalCase:
    id: str
    question: str
    expected_keywords: list[str] = field(default_factory=list)
    must_mention_source: bool = False
    notes: str = ""


@dataclass
class EvalCaseResult:
    case_id: str
    question: str
    answer: str
    keyword_hit_rate: float
    missing_keywords: list[str]
    judge_scores: dict[str, Any] | None
    passed: bool
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class EvalReport:
    total: int
    passed: int
    failed: int
    pass_rate: float
    avg_prompt_quality: float | None
    avg_answer_quality: float | None
    avg_faithfulness: float | None
    cases: list[EvalCaseResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_eval_cases(path: Path) -> list[EvalCase]:
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    return [
        EvalCase(
            id=item["id"],
            question=item["question"],
            expected_keywords=item.get("expected_keywords", []),
            must_mention_source=item.get("must_mention_source", False),
            notes=item.get("notes", ""),
        )
        for item in data
    ]


class EvalRunner:
    """Run a fixed question set against a project's vector store and score results."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self.judge = OllamaPromptEvaluator(self.settings)

    def run(
        self,
        persist_directory: str,
        cases: list[EvalCase],
        k: int = 5,
        run_judge: bool = True,
    ) -> EvalReport:
        store = ChromaVectorStore.load(
            persist_directory=persist_directory,
            settings=self.settings,
        )
        from multimodal_rag.context.strategies import RagContextStrategy

        pipeline = QueryPipeline(
            context_strategy=RagContextStrategy(store),
            settings=self.settings,
            enable_guardrails=False,
        )

        results: list[EvalCaseResult] = []
        prompt_scores: list[float] = []
        answer_scores: list[float] = []
        faith_scores: list[float] = []

        for case in cases:
            ask_result = pipeline.ask(case.question, k=k, run_evaluation=False)
            answer_lower = ask_result.answer.lower()
            missing = [kw for kw in case.expected_keywords if kw.lower() not in answer_lower]
            hit_rate = (
                1.0
                if not case.expected_keywords
                else (len(case.expected_keywords) - len(missing)) / len(case.expected_keywords)
            )

            judge_scores = None
            if run_judge:
                context = "\n\n".join(
                    chunk["content"] for chunk in ask_result.retrieved_chunks
                )
                evaluation = self.judge.evaluate(case.question, ask_result.answer, context)
                judge_scores = asdict(evaluation)
                prompt_scores.append(evaluation.prompt_quality_score)
                answer_scores.append(evaluation.answer_quality_score)
                faith_scores.append(evaluation.faithfulness_score)

            passed = hit_rate >= 0.5
            if case.must_mention_source:
                passed = passed and any(
                    "source" in chunk.get("metadata", {})
                    or chunk.get("metadata", {}).get("source_filename")
                    for chunk in ask_result.retrieved_chunks
                )

            results.append(
                EvalCaseResult(
                    case_id=case.id,
                    question=case.question,
                    answer=ask_result.answer,
                    keyword_hit_rate=hit_rate,
                    missing_keywords=missing,
                    judge_scores=judge_scores,
                    passed=passed,
                    details={"interaction_id": ask_result.interaction_id},
                )
            )

        passed_count = sum(1 for item in results if item.passed)
        total = len(results)

        def avg(values: list[float]) -> float | None:
            return round(sum(values) / len(values), 2) if values else None

        return EvalReport(
            total=total,
            passed=passed_count,
            failed=total - passed_count,
            pass_rate=round(passed_count / total, 3) if total else 0.0,
            avg_prompt_quality=avg(prompt_scores),
            avg_answer_quality=avg(answer_scores),
            avg_faithfulness=avg(faith_scores),
            cases=results,
        )
