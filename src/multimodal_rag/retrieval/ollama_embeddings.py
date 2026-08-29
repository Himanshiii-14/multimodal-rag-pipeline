from langchain_ollama import OllamaEmbeddings

from multimodal_rag.config import Settings


class OllamaEmbedder:
    """Ollama-backed embedding model."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self._embeddings = OllamaEmbeddings(model=self.settings.embedding_model)

    @property
    def langchain_embeddings(self):
        return self._embeddings

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embeddings.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._embeddings.embed_query(text)
