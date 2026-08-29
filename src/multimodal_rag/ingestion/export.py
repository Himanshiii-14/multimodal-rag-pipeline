import json
from pathlib import Path

from langchain_core.documents import Document


def export_chunks_to_json(
    chunks: list[Document],
    filename: str = "chunks_export.json",
) -> list[dict]:
    """Export processed chunks to a clean JSON file."""

    export_data = []

    for i, doc in enumerate(chunks, start=1):
        chunk_data = {
            "chunk_id": i,
            "enhanced_content": doc.page_content,
            "metadata": {
                "original_content": json.loads(
                    doc.metadata.get("original_content", "{}")
                ),
                **{
                    key: value
                    for key, value in doc.metadata.items()
                    if key != "original_content"
                },
            },
        }
        export_data.append(chunk_data)

    output_path = Path(filename)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(export_data, file, indent=2, ensure_ascii=False)

    print(f"Exported {len(export_data)} chunks to {filename}")
    return export_data
