from dataclasses import asdict
from datetime import date

from langchain_core.documents import Document

from multimodal_rag.config import Settings
from multimodal_rag.evaluation.json_store import JsonInteractionStore
from multimodal_rag.evaluation.llm_judge import OllamaPromptEvaluator
from multimodal_rag.factories.guardrails import GuardrailFactory
from multimodal_rag.feedback.json_store import JsonFeedbackStore
from multimodal_rag.generation.ollama_generator import OllamaAnswerGenerator
from multimodal_rag.interfaces.answer_generator import AnswerGenerator
from multimodal_rag.interfaces.context_strategy import ContextStrategy
from multimodal_rag.interfaces.feedback_store import FeedbackStore
from multimodal_rag.interfaces.guardrail import Guardrail, GuardrailResult
from multimodal_rag.interfaces.interaction_store import InteractionStore
from multimodal_rag.interfaces.prompt_evaluator import PromptEvaluator
from multimodal_rag.logging_config import get_logger, log_step
from multimodal_rag.matching.jd_rubric import JDRubricMatcher
from multimodal_rag.models.interaction import InteractionRecord, RetrievedChunk, UserFeedback
from multimodal_rag.models.query_result import AskResult
from multimodal_rag.retrieval.chroma_store import ChromaVectorStore

logger = get_logger("multimodal_rag.query")


class QueryPipeline:
    """Answer questions using a pluggable context strategy (RAG or full-context LLM)."""

    def __init__(
        self,
        context_strategy: ContextStrategy | None = None,
        answer_generator: AnswerGenerator | None = None,
        prompt_evaluator: PromptEvaluator | None = None,
        interaction_store: InteractionStore | None = None,
        feedback_store: FeedbackStore | None = None,
        guardrail: Guardrail | None = None,
        jd_matcher: JDRubricMatcher | None = None,
        settings: Settings | None = None,
        enable_guardrails: bool = True,
        # Back-compat: allow old callers that pass vector_store only
        vector_store: ChromaVectorStore | None = None,
    ):
        self.settings = settings or Settings()
        if context_strategy is None and vector_store is not None:
            from multimodal_rag.context.strategies import RagContextStrategy

            context_strategy = RagContextStrategy(vector_store)

        self.context_strategy = context_strategy
        self.answer_generator = answer_generator or OllamaAnswerGenerator(self.settings)
        self.prompt_evaluator = prompt_evaluator or OllamaPromptEvaluator(self.settings)
        self.interaction_store = interaction_store or JsonInteractionStore(self.settings)
        self.feedback_store = feedback_store or JsonFeedbackStore(self.settings)
        self.enable_guardrails = enable_guardrails and self.settings.guardrails_enabled
        self.guardrail = guardrail or (
            GuardrailFactory(self.settings).create() if self.enable_guardrails else None
        )
        self.jd_matcher = jd_matcher or JDRubricMatcher(self.settings)

    def ask(
        self,
        question: str,
        k: int | None = None,
        run_evaluation: bool = True,
        job_description: str | None = None,
    ) -> AskResult:
        if self.context_strategy is None:
            raise ValueError("context_strategy is required to ask questions")

        k = k or self.settings.retrieval_k
        today = date.today().isoformat()
        mode = getattr(self.context_strategy, "name", "unknown")
        logger.info(
            "ASK question=%r mode=%s k=%s evaluate=%s jd=%s",
            question,
            mode,
            k,
            run_evaluation,
            bool(job_description),
        )

        if self.guardrail is not None:
            with log_step(logger, "guardrails"):
                guard_result = self.guardrail.check(question)
            if not guard_result.allowed:
                return self._blocked_result(question, guard_result)

        with log_step(logger, f"build context ({mode})", k=k):
            bundle = self.context_strategy.build_context(question, k=k)

        retrieved_docs = bundle.documents
        logger.info("Context chunks=%s mode=%s", len(retrieved_docs), bundle.mode)
        for index, doc in enumerate(retrieved_docs, start=1):
            source = doc.metadata.get("source_filename", "unknown")
            logger.info("  chunk %s | source=%s | chars=%s", index, source, len(doc.page_content))

        retrieved_chunks = self._docs_to_retrieved_chunks(retrieved_docs)
        context = bundle.context_text
        attribution = (bundle.metadata or {}).get("attribution") or ""
        if attribution:
            context = f"{attribution}\n\n{context}"

        if not retrieved_docs:
            answer = (
                "I could not find relevant document content for this question. "
                "Upload/process documents, or switch answer mode if chunks are missing."
            )
            interaction = InteractionRecord.create(
                question=question,
                answer=answer,
                retrieved_chunks=[],
                prompt_version=getattr(self.answer_generator, "prompt_version", "v1"),
                evaluation=None,
                metadata={"answer_mode": mode, "empty_context": True},
            )
            self.interaction_store.save(interaction)
            return AskResult(
                question=question,
                answer=answer,
                interaction_id=interaction.id,
                retrieved_chunks=[],
                metadata={"answer_mode": mode, "empty_context": True},
            )

        jd_match_dict = None
        if job_description and job_description.strip():
            with log_step(logger, "jd rubric match"):
                jd_result = self.jd_matcher.match(
                    question=question,
                    job_description=job_description,
                    context=context,
                    today=today,
                )
                jd_match_dict = jd_result.to_dict()
                answer = jd_result.to_markdown()
        else:
            with log_step(logger, "generate answer", model=self.settings.answer_model):
                answer = self.answer_generator.generate(question, context, today=today)

        evaluation = None
        evaluation_dict = None
        if run_evaluation:
            with log_step(logger, "evaluate answer", model=self.settings.judge_model):
                evaluation = self.prompt_evaluator.evaluate(
                    question=question,
                    answer=answer,
                    context=context,
                )
            evaluation_dict = asdict(evaluation)
        else:
            logger.info("SKIP  evaluation disabled")

        prompt_version = getattr(self.answer_generator, "prompt_version", "v1")
        interaction = InteractionRecord.create(
            question=question,
            answer=answer,
            retrieved_chunks=retrieved_chunks,
            prompt_version=prompt_version,
            evaluation=evaluation_dict,
            metadata={
                "retrieval_k": k,
                "today": today,
                "jd_match": bool(jd_match_dict),
                "answer_mode": mode,
                "candidate_scope": bundle.metadata.get("candidate_scope"),
                "is_comparison": bundle.metadata.get("is_comparison"),
                "context_meta": {
                    key: value
                    for key, value in bundle.metadata.items()
                    if key != "attribution"
                },
            },
        )
        self.interaction_store.save(interaction)

        return AskResult(
            question=question,
            answer=answer,
            interaction_id=interaction.id,
            retrieved_chunks=[asdict(chunk) for chunk in retrieved_chunks],
            evaluation=evaluation,
            metadata={
                "prompt_version": prompt_version,
                "retrieval_k": k,
                "today": today,
                "answer_mode": mode,
                "candidate_scope": bundle.metadata.get("candidate_scope"),
                "is_comparison": bundle.metadata.get("is_comparison"),
                "sources_used": [
                    chunk.metadata.get("source_filename")
                    for chunk in retrieved_chunks
                    if chunk.metadata.get("source_filename")
                ],
            },
            blocked=False,
            jd_match=jd_match_dict,
        )

    def _blocked_result(self, question: str, guard_result: GuardrailResult) -> AskResult:
        answer = (
            f"**Blocked by guardrail (`{guard_result.rule_name}`)**\n\n"
            f"{guard_result.reason}"
        )
        interaction = InteractionRecord.create(
            question=question,
            answer=answer,
            retrieved_chunks=[],
            prompt_version="guardrail",
            evaluation=None,
            metadata={
                "blocked": True,
                "guardrail": asdict(guard_result),
            },
        )
        self.interaction_store.save(interaction)
        logger.info(
            "ASK blocked by %s: %s",
            guard_result.rule_name,
            guard_result.reason,
        )
        return AskResult(
            question=question,
            answer=answer,
            interaction_id=interaction.id,
            retrieved_chunks=[],
            evaluation=None,
            metadata={"blocked": True},
            blocked=True,
            guardrail=asdict(guard_result),
        )

    def submit_feedback(
        self,
        interaction_id: str,
        rating: int,
        comment: str = "",
    ) -> UserFeedback:
        if rating < 1 or rating > 5:
            raise ValueError("Rating must be between 1 and 5.")

        interaction = self.interaction_store.get(interaction_id)
        if interaction is None:
            raise ValueError(f"Interaction not found: {interaction_id}")

        feedback = UserFeedback.create(
            interaction_id=interaction_id,
            rating=rating,
            comment=comment,
        )
        self.feedback_store.save(feedback)
        return feedback

    def _docs_to_retrieved_chunks(
        self,
        documents: list[Document],
    ) -> list[RetrievedChunk]:
        chunks = []
        for index, doc in enumerate(documents, start=1):
            chunks.append(
                RetrievedChunk(
                    chunk_id=str(doc.metadata.get("chunk_id", index)),
                    content=doc.page_content,
                    metadata=dict(doc.metadata),
                    score=doc.metadata.get("score"),
                )
            )
        return chunks
