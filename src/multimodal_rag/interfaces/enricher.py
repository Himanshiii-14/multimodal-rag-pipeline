from typing import Any, Protocol

from langchain_core.documents import Document


class Enricher(Protocol):
    """Enhance raw chunks into LangChain documents."""

    def enrich(self, chunks: list[Any]) -> list[Document]:
        ...
