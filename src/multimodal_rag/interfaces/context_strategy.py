from dataclasses import dataclass, field
from typing import Any, Protocol

from langchain_core.documents import Document


@dataclass
class ContextBundle:
    """Context produced by a context strategy for answering."""

    documents: list[Document]
    mode: str
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def context_text(self) -> str:
        sections = []
        for index, doc in enumerate(self.documents, start=1):
            source = doc.metadata.get("source_filename", "unknown source")
            sections.append(f"[Chunk {index} | Source: {source}]\n{doc.page_content}")
        return "\n\n".join(sections)


class ContextStrategy(Protocol):
    """Strategy for building LLM context from project knowledge."""

    name: str

    def build_context(self, question: str, k: int | None = None) -> ContextBundle:
        ...
