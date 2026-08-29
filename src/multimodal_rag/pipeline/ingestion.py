import json
from typing import Any

from multimodal_rag.config import Settings
from multimodal_rag.ingestion.export import export_chunks_to_json
from multimodal_rag.ingestion.ollama_enricher import OllamaVisionEnricher
from multimodal_rag.ingestion.title_chunker import TitleChunker
from multimodal_rag.ingestion.unstructured_parser import UnstructuredPdfParser
from multimodal_rag.interfaces.chunker import Chunker
from multimodal_rag.interfaces.document_parser import DocumentParser
from multimodal_rag.interfaces.enricher import Enricher
from multimodal_rag.interfaces.progress import ProgressCallback
from multimodal_rag.retrieval.chroma_store import ChromaVectorStore


def _count_element_stats(elements) -> dict[str, int]:
    stats = {
        "text_sections": 0,
        "tables": 0,
        "images": 0,
        "titles_headers": 0,
        "other_elements": 0,
    }

    title_categories = {"Title", "Header"}
    text_categories = {
        "NarrativeText",
        "Text",
        "ListItem",
        "UncategorizedText",
        "Footer",
        "FigureCaption",
    }

    for element in elements:
        category = getattr(element, "category", "Other")
        if category == "Table":
            stats["tables"] += 1
        elif category == "Image":
            stats["images"] += 1
        elif category in title_categories:
            stats["titles_headers"] += 1
        elif category in text_categories:
            stats["text_sections"] += 1
        else:
            stats["other_elements"] += 1

    return stats


class IngestionPipeline:
    """Orchestrates document ingestion into the vector store."""

    def __init__(
        self,
        parser: DocumentParser | None = None,
        chunker: Chunker | None = None,
        enricher: Enricher | None = None,
        settings: Settings | None = None,
    ):
        self.settings = settings or Settings()
        self.parser = parser or UnstructuredPdfParser()
        self.chunker = chunker or TitleChunker(self.settings)
        self.enricher = enricher or OllamaVisionEnricher(self.settings)

    def run(
        self,
        pdf_path: str,
        persist_directory: str | None = None,
        export_path: str | None = None,
        on_progress: ProgressCallback | None = None,
        document_metadata: dict[str, Any] | None = None,
    ) -> tuple[ChromaVectorStore, list[dict[str, Any]]]:
        def report(step: str, status: str, data: dict | None = None) -> None:
            if on_progress:
                on_progress(step, status, data)

        report("upload", "completed")
        report("queued", "completed")

        report("partitioning", "running")
        elements = self.parser.parse(pdf_path)
        partition_stats = _count_element_stats(elements)
        report("partitioning", "completed", partition_stats)

        report("chunking", "running")
        chunks = self.chunker.chunk(elements)
        chunk_sizes = [len(chunk.text) for chunk in chunks if getattr(chunk, "text", None)]
        avg_chunk_size = round(sum(chunk_sizes) / len(chunk_sizes)) if chunk_sizes else 0
        report(
            "chunking",
            "completed",
            {
                "atomic_elements": len(elements),
                "chunks_created": len(chunks),
                "average_chunk_size": avg_chunk_size,
            },
        )

        report("summarisation", "running", {"processed": 0, "total": len(chunks)})

        def summarisation_progress(current: int, total: int) -> None:
            report("summarisation", "running", {"processed": current, "total": total})

        documents = self.enricher.enrich(chunks, on_progress=summarisation_progress)
        if document_metadata:
            for doc in documents:
                doc.metadata.update(document_metadata)
        report("summarisation", "completed", {"processed": len(chunks), "total": len(chunks)})

        exported_chunks: list[dict[str, Any]] = []
        if export_path:
            exported_chunks = export_chunks_to_json(documents, export_path)

        report("vectorization", "running")
        vector_store = ChromaVectorStore.from_documents(
            documents=documents,
            persist_directory=persist_directory or self.settings.persist_directory,
            settings=self.settings,
        )
        report("vectorization", "completed", {"chunks_stored": len(documents)})
        report("view_chunks", "completed", {"chunks_stored": len(documents)})

        print("Pipeline completed successfully!")
        return vector_store, exported_chunks
