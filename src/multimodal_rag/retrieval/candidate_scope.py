"""Resolve which resume/source a question is about to avoid cross-candidate confusion."""

from __future__ import annotations

import re
from dataclasses import dataclass

from langchain_core.documents import Document


# Map common name tokens -> substrings expected in source_filename
KNOWN_CANDIDATES: dict[str, list[str]] = {
    "himanshi": ["himanshi", "mishra"],
    "shantanu": ["shantanu", "singh"],
}


@dataclass
class CandidateScope:
    """Which candidates the question is about."""

    names: list[str]
    is_comparison: bool
    source_filters: list[str]


COMPARISON_PATTERNS = [
    r"\b(compare|comparison|versus|vs\.?|between|among|better|who has|which candidate)\b",
]


def detect_candidate_scope(question: str) -> CandidateScope:
    text = question.lower()
    found = [name for name in KNOWN_CANDIDATES if name in text]
    is_comparison = any(re.search(p, text) for p in COMPARISON_PATTERNS) or len(found) > 1

    source_filters: list[str] = []
    for name in found:
        source_filters.extend(KNOWN_CANDIDATES[name])

    return CandidateScope(
        names=found,
        is_comparison=is_comparison,
        source_filters=list(dict.fromkeys(source_filters)),
    )


def source_matches_filters(source_filename: str | None, filters: list[str]) -> bool:
    if not filters:
        return True
    source = (source_filename or "").lower()
    return any(token in source for token in filters)


def filter_docs_for_scope(
    documents: list[Document],
    scope: CandidateScope,
) -> list[Document]:
    """Keep only docs from the named candidate when the question is about one person."""
    if not scope.names:
        return documents

    # Comparison / multi-candidate: keep all matching named candidates' sources
    if scope.is_comparison:
        if not scope.source_filters:
            return documents
        filtered = [
            doc
            for doc in documents
            if source_matches_filters(doc.metadata.get("source_filename"), scope.source_filters)
        ]
        return filtered or documents

    # Single candidate: hard-filter to that resume only
    filtered = [
        doc
        for doc in documents
        if source_matches_filters(doc.metadata.get("source_filename"), scope.source_filters)
    ]
    return filtered


def build_source_attribution_note(scope: CandidateScope) -> str:
    if not scope.names:
        return ""
    if scope.is_comparison:
        names = ", ".join(n.title() for n in scope.names)
        return (
            f"CANDIDATE SCOPE: This is a comparison involving: {names}. "
            "Attribute each fact ONLY to the candidate whose Source filename matches. "
            "Never mix employers/dates/CPI across candidates."
        )
    name = scope.names[0].title()
    return (
        f"CANDIDATE SCOPE: Answer ONLY about {name}. "
        "Use ONLY chunks whose Source filename belongs to that candidate. "
        "Ignore any other candidate's employers, dates, CPI, or skills even if present nearby."
    )
