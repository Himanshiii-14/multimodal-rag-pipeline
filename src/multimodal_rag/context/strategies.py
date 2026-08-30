"""Context-building strategies: RAG vs full-chunk LLM stuffing."""

from __future__ import annotations

from typing import Any

from langchain_core.documents import Document

from multimodal_rag.interfaces.context_strategy import ContextBundle
from multimodal_rag.logging_config import get_logger
from multimodal_rag.retrieval.candidate_scope import (
    build_source_attribution_note,
    detect_candidate_scope,
    filter_docs_for_scope,
)
from multimodal_rag.retrieval.chroma_store import ChromaVectorStore

logger = get_logger("multimodal_rag.context")


class RagContextStrategy:
    """Retrieve top-k chunks via embeddings (current RAG behavior)."""

    name = "rag"

    def __init__(self, vector_store: ChromaVectorStore):
        self.vector_store = vector_store

    def build_context(self, question: str, k: int | None = None) -> ContextBundle:
        k = k or 3
        scope = detect_candidate_scope(question)
        oversample = 5 if scope.names else 1
        raw_docs = self.vector_store.similarity_search_with_oversample(
            question,
            k=k,
            oversample=oversample,
        )
        documents = filter_docs_for_scope(raw_docs, scope)[:k]
        attribution = build_source_attribution_note(scope)

        logger.info(
            "RAG context scope=%s comparison=%s chunks=%s",
            scope.names,
            scope.is_comparison,
            len(documents),
        )

        return ContextBundle(
            documents=documents,
            mode=self.name,
            metadata={
                "candidate_scope": scope.names,
                "is_comparison": scope.is_comparison,
                "attribution": attribution,
                "retrieval_k": k,
            },
        )


class FullContextStrategy:
    """Stuff stored chunks into the LLM without vector retrieval (LLM-based mode)."""

    name = "llm"

    def __init__(
        self,
        chunk_documents: list[Document],
        max_chars: int = 120_000,
    ):
        self.chunk_documents = chunk_documents
        self.max_chars = max_chars

    def build_context(self, question: str, k: int | None = None) -> ContextBundle:
        scope = detect_candidate_scope(question)
        documents = filter_docs_for_scope(list(self.chunk_documents), scope)
        attribution = build_source_attribution_note(scope)

        # Prefer original resume text for LLM mode; fall back to page_content
        normalized: list[Document] = []
        total = 0
        truncated = False
        for doc in documents:
            text = doc.page_content
            original = doc.metadata.get("original_text")
            if original:
                text = original
            if total + len(text) > self.max_chars:
                remaining = self.max_chars - total
                if remaining <= 0:
                    truncated = True
                    break
                text = text[:remaining]
                truncated = True
            normalized.append(
                Document(
                    page_content=text,
                    metadata=dict(doc.metadata),
                )
            )
            total += len(text)
            if truncated:
                break

        logger.info(
            "LLM full-context scope=%s comparison=%s chunks=%s/%s chars=%s truncated=%s",
            scope.names,
            scope.is_comparison,
            len(normalized),
            len(self.chunk_documents),
            total,
            truncated,
        )

        return ContextBundle(
            documents=normalized,
            mode=self.name,
            metadata={
                "candidate_scope": scope.names,
                "is_comparison": scope.is_comparison,
                "attribution": attribution,
                "chunk_count": len(normalized),
                "char_count": total,
                "truncated": truncated,
                "max_chars": self.max_chars,
            },
        )


def documents_from_project_chunks(
    documents_payload: list[dict[str, Any]],
) -> list[Document]:
    """Convert stored project document chunk payloads into LangChain Documents."""
    result: list[Document] = []
    for document in documents_payload:
        if document.get("status") != "completed":
            continue
        source = document.get("filename", "unknown")
        for chunk in document.get("chunks") or []:
            content = chunk.get("original_text") or chunk.get("summary") or chunk.get("preview") or ""
            if not content.strip():
                continue
            result.append(
                Document(
                    page_content=content,
                    metadata={
                        "source_filename": chunk.get("source_filename") or source,
                        "document_id": document.get("id"),
                        "chunk_id": chunk.get("id"),
                        "original_text": chunk.get("original_text") or content,
                        "content_types": chunk.get("types") or ["text"],
                    },
                )
            )
    return result
