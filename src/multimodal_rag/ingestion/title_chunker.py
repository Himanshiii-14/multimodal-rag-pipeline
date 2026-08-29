from unstructured.chunking.title import chunk_by_title

from multimodal_rag.config import Settings


class TitleChunker:
    """Create intelligent chunks using title-based strategy."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()

    def chunk(self, elements):
        print("Creating smart chunks...")

        chunks = chunk_by_title(
            elements,
            max_characters=self.settings.chunk_max_characters,
            new_after_n_chars=self.settings.chunk_new_after_n_chars,
            combine_text_under_n_chars=self.settings.chunk_combine_text_under_n_chars,
        )

        print(f"Created {len(chunks)} chunks")
        return chunks
