import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


@dataclass
class Settings:
    """Central configuration for the RAG pipeline."""

    project_root: Path = field(default_factory=lambda: Path(__file__).resolve().parents[2])

    # Ingestion
    vision_model: str = field(default_factory=lambda: _env("OLLAMA_VISION_MODEL", "llama3.2-vision"))
    embedding_model: str = field(default_factory=lambda: _env("OLLAMA_EMBED_MODEL", "nomic-embed-text"))
    chunk_max_characters: int = 3000
    chunk_new_after_n_chars: int = 2400
    chunk_combine_text_under_n_chars: int = 500

    # Retrieval
    persist_directory: str = "db/chroma_db"
    retrieval_k: int = 3

    # Generation — requires a text chat model (NOT the vision model)
    answer_model: str = field(default_factory=lambda: _env("OLLAMA_ANSWER_MODEL", "llama3.2"))
    answer_temperature: float = 0.0

    # Evaluation
    judge_model: str = field(default_factory=lambda: _env("OLLAMA_JUDGE_MODEL", _env("OLLAMA_ANSWER_MODEL", "llama3.2")))
    judge_temperature: float = 0.0

    # Storage
    interactions_path: str = "data/interactions.json"
    feedback_path: str = "data/feedback.json"

    def resolve_path(self, relative_path: str) -> Path:
        path = Path(relative_path)
        if path.is_absolute():
            return path
        return self.project_root / path
