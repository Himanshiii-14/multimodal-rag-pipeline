from multimodal_rag.context.strategies import (
    FullContextStrategy,
    RagContextStrategy,
    documents_from_project_chunks,
)
from multimodal_rag.interfaces.context_strategy import ContextBundle, ContextStrategy
from multimodal_rag.retrieval.chroma_store import ChromaVectorStore

ANSWER_MODES = ("rag", "llm")


class ContextStrategyFactory:
    """Build the project-level context strategy (RAG vs full-chunk LLM)."""

    def __init__(self, max_chars: int = 120_000):
        self.max_chars = max_chars

    def create(
        self,
        mode: str,
        *,
        vector_store: ChromaVectorStore | None = None,
        chunk_documents: list | None = None,
    ) -> ContextStrategy:
        normalized = (mode or "rag").lower().strip()
        if normalized not in ANSWER_MODES:
            raise ValueError(f"Unknown answer_mode '{mode}'. Use one of: {ANSWER_MODES}")

        if normalized == "rag":
            if vector_store is None:
                raise ValueError("RAG mode requires a vector_store")
            return RagContextStrategy(vector_store)

        docs = chunk_documents or []
        if not docs:
            raise ValueError(
                "LLM full-context mode has no stored chunks. "
                "Upload and process documents first."
            )
        return FullContextStrategy(docs, max_chars=self.max_chars)


__all__ = [
    "ANSWER_MODES",
    "ContextBundle",
    "ContextStrategy",
    "ContextStrategyFactory",
    "FullContextStrategy",
    "RagContextStrategy",
    "documents_from_project_chunks",
]
