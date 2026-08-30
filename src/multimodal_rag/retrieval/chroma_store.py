from langchain_chroma import Chroma
from langchain_core.documents import Document

from multimodal_rag.config import Settings
from multimodal_rag.retrieval.ollama_embeddings import OllamaEmbedder


class ChromaVectorStore:
    """ChromaDB vector store backed by Ollama embeddings."""

    def __init__(
        self,
        embedder: OllamaEmbedder | None = None,
        settings: Settings | None = None,
        persist_directory: str | None = None,
    ):
        self.settings = settings or Settings()
        self.embedder = embedder or OllamaEmbedder(self.settings)
        self.persist_directory = persist_directory or self.settings.persist_directory
        self._store: Chroma | None = None

    @classmethod
    def from_documents(
        cls,
        documents: list[Document],
        persist_directory: str | None = None,
        settings: Settings | None = None,
    ) -> "ChromaVectorStore":
        instance = cls(settings=settings, persist_directory=persist_directory)
        instance.add_documents(documents)
        return instance

    @classmethod
    def load(
        cls,
        persist_directory: str | None = None,
        settings: Settings | None = None,
    ) -> "ChromaVectorStore":
        instance = cls(settings=settings, persist_directory=persist_directory)
        instance._ensure_store()
        return instance

    def _ensure_store(self) -> Chroma:
        if self._store is None:
            self._store = Chroma(
                embedding_function=self.embedder.langchain_embeddings,
                persist_directory=self.settings.resolve_path(self.persist_directory).as_posix(),
                collection_metadata={"hnsw:space": "cosine"},
            )
        return self._store

    def add_documents(self, documents: list[Document]) -> None:
        print("Creating Ollama embeddings and storing in ChromaDB...")
        persist_path = self.settings.resolve_path(self.persist_directory)

        if self._store is None and persist_path.exists():
            self._ensure_store()

        if self._store is None:
            print("   -> Creating vector store...")
            self._store = Chroma.from_documents(
                documents=documents,
                embedding=self.embedder.langchain_embeddings,
                persist_directory=persist_path.as_posix(),
                collection_metadata={"hnsw:space": "cosine"},
            )
        else:
            print("   -> Adding documents to existing vector store...")
            self._store.add_documents(documents)

        print("   -> Finished storing documents")
        print(f"Vector store saved to {self.persist_directory}")

    def similarity_search(
        self,
        query: str,
        k: int = 3,
        filter: dict | None = None,
    ) -> list[Document]:
        store = self._ensure_store()
        if filter:
            return store.similarity_search(query, k=k, filter=filter)
        return store.similarity_search(query, k=k)

    def similarity_search_with_oversample(
        self,
        query: str,
        k: int = 3,
        oversample: int = 4,
    ) -> list[Document]:
        """Fetch more candidates so post-filters (e.g. by source) still have enough chunks."""
        fetch_k = max(k * oversample, k)
        return self._ensure_store().similarity_search(query, k=fetch_k)
