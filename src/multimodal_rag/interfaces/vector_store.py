from typing import Any, Protocol

from langchain_core.documents import Document


class VectorStore(Protocol):
    """Persist and retrieve document embeddings."""

    def add_documents(self, documents: list[Document]) -> None:
        ...

    def as_retriever(self, search_kwargs: dict[str, Any] | None = None):
        ...

    def similarity_search(self, query: str, k: int = 3) -> list[Document]:
        ...
