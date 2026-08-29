from typing import Any, Protocol


class Chunker(Protocol):
    """Split parsed document elements into chunks."""

    def chunk(self, elements: list[Any]) -> list[Any]:
        ...
