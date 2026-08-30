from typing import Protocol

from langchain_core.documents import Document


class VectorStore(Protocol):
    """Persist and retrieve document embeddings."""

    def add_documents(self, documents: list[Document]) -> None:
        ...

    def similarity_search(
        self,
        query: str,
        k: int = 3,
        filter: dict | None = None,
    ) -> list[Document]:
        ...

    def similarity_search_with_oversample(
        self,
        query: str,
        k: int = 3,
        oversample: int = 4,
    ) -> list[Document]:
        ...
