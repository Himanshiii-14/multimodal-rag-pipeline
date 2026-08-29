from dataclasses import asdict

from langchain_core.documents import Document

from multimodal_rag.config import Settings
from multimodal_rag.evaluation.json_store import JsonInteractionStore
from multimodal_rag.evaluation.llm_judge import OllamaPromptEvaluator
from multimodal_rag.feedback.json_store import JsonFeedbackStore
from multimodal_rag.generation.ollama_generator import OllamaAnswerGenerator
from multimodal_rag.interfaces.answer_generator import AnswerGenerator
from multimodal_rag.interfaces.feedback_store import FeedbackStore
from multimodal_rag.interfaces.interaction_store import InteractionStore
from multimodal_rag.interfaces.prompt_evaluator import PromptEvaluator
from multimodal_rag.logging_config import get_logger, log_step
from multimodal_rag.models.interaction import InteractionRecord, RetrievedChunk, UserFeedback
from multimodal_rag.models.query_result import AskResult
from multimodal_rag.retrieval.chroma_store import ChromaVectorStore

logger = get_logger("multimodal_rag.query")

class QueryPipeline:
    """Retrieve, generate, evaluate, and log RAG interactions."""

    def __init__(
        self,
        vector_store: ChromaVectorStore,
        answer_generator: AnswerGenerator | None = None,
        prompt_evaluator: PromptEvaluator | None = None,
        interaction_store: InteractionStore | None = None,
        feedback_store: FeedbackStore | None = None,
        settings: Settings | None = None,
    ):
        self.settings = settings or Settings()
        self.vector_store = vector_store
        self.answer_generator = answer_generator or OllamaAnswerGenerator(self.settings)
        self.prompt_evaluator = prompt_evaluator or OllamaPromptEvaluator(self.settings)
        self.interaction_store = interaction_store or JsonInteractionStore(self.settings)
        self.feedback_store = feedback_store or JsonFeedbackStore(self.settings)

    def ask(
        self,
        question: str,
        k: int | None = None,
        run_evaluation: bool = True,
    ) -> AskResult:
        k = k or self.settings.retrieval_k
        logger.info("ASK question=%r k=%s evaluate=%s", question, k, run_evaluation)

        with log_step(logger, "retrieve chunks", k=k):
            retrieved_docs = self.vector_store.similarity_search(question, k=k)

        logger.info("Retrieved %s chunks", len(retrieved_docs))
        for index, doc in enumerate(retrieved_docs, start=1):
            source = doc.metadata.get("source_filename", "unknown")
            logger.info("  chunk %s | source=%s | chars=%s", index, source, len(doc.page_content))

        retrieved_chunks = self._docs_to_retrieved_chunks(retrieved_docs)
        context = self._build_context(retrieved_docs)

        with log_step(logger, "generate answer", model=self.settings.answer_model):
            answer = self.answer_generator.generate(question, context)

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
            metadata={"retrieval_k": k},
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
            },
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

    def _build_context(self, documents: list[Document]) -> str:
        sections = []
        for index, doc in enumerate(documents, start=1):
            source = doc.metadata.get("source_filename", "unknown source")
            sections.append(f"[Chunk {index} | Source: {source}]\n{doc.page_content}")
        return "\n\n".join(sections)
