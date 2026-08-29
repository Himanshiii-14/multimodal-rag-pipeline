from typing import Any, Protocol


class DocumentParser(Protocol):
    """Parse a document file into structured elements."""

    def parse(self, file_path: str) -> list[Any]:
        ...
