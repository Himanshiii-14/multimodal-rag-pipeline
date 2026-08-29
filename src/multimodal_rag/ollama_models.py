"""Check which Ollama models are available locally."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

from multimodal_rag.config import Settings


@dataclass
class ModelStatus:
    name: str
    available: bool
    purpose: str


def list_local_models() -> set[str]:
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except (subprocess.SubprocessError, FileNotFoundError):
        return set()

    models: set[str] = set()
    for line in result.stdout.splitlines()[1:]:
        if not line.strip():
            continue
        name = line.split()[0]
        models.add(name)
        if ":" in name:
            models.add(name.split(":")[0])
    return models


def _is_available(requested: str, installed: set[str]) -> bool:
    if requested in installed:
        return True
    base = requested.split(":")[0]
    return any(model == base or model.startswith(f"{base}:") for model in installed)


def check_required_models(settings: Settings | None = None) -> list[ModelStatus]:
    settings = settings or Settings()
    installed = list_local_models()

    required = [
        (settings.embedding_model, "Embeddings for vector search"),
        (settings.vision_model, "Multimodal enrichment during ingestion"),
        (settings.answer_model, "Answer generation in chat"),
        (settings.judge_model, "LLM-as-judge evaluation"),
    ]

    seen: set[str] = set()
    statuses: list[ModelStatus] = []
    for name, purpose in required:
        if name in seen:
            continue
        seen.add(name)
        statuses.append(
            ModelStatus(
                name=name,
                available=_is_available(name, installed),
                purpose=purpose,
            )
        )
    return statuses


def missing_models(settings: Settings | None = None) -> list[str]:
    return [item.name for item in check_required_models(settings) if not item.available]
