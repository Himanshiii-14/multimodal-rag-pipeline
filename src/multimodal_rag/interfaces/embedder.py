from typing import Protocol


class Embedder(Protocol):
    """Create vector embeddings for text."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_query(self, text: str) -> list[float]:
        ...
