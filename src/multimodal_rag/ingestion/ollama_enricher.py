import json
from typing import Callable

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage
from langchain_ollama import ChatOllama

from multimodal_rag.config import Settings


def separate_content_types(chunk):
    """Analyze what types of content are present in a chunk."""

    content_data = {
        "text": chunk.text,
        "tables": [],
        "images": [],
        "types": ["text"],
    }

    if hasattr(chunk, "metadata") and hasattr(chunk.metadata, "orig_elements"):
        for element in chunk.metadata.orig_elements:
            element_type = type(element).__name__

            if element_type == "Table":
                content_data["types"].append("table")
                table_html = getattr(
                    element.metadata,
                    "text_as_html",
                    element.text,
                )
                content_data["tables"].append(table_html)

            elif element_type == "Image":
                if (
                    hasattr(element, "metadata")
                    and hasattr(element.metadata, "image_base64")
                    and element.metadata.image_base64
                ):
                    content_data["types"].append("image")
                    content_data["images"].append(element.metadata.image_base64)

    content_data["types"] = list(set(content_data["types"]))
    return content_data


class OllamaVisionEnricher:
    """Enhance chunks with Ollama vision summaries for multimodal content."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self._llm = ChatOllama(
            model=self.settings.vision_model,
            temperature=0,
        )

    def create_ai_enhanced_summary(
        self,
        text: str,
        tables: list[str] | None = None,
        images: list[str] | None = None,
    ) -> str:
        tables = tables or []
        images = images or []

        try:
            prompt_text = f"""
You are creating a searchable description
for a document retrieval system.

Your job is to analyze the document content
and create a detailed description that can
be used later for semantic search.

TEXT CONTENT:
{text}
"""

            if tables:
                prompt_text += "\n\nTABLES:\n"
                for i, table in enumerate(tables):
                    prompt_text += f"\nTable {i + 1}:\n{table}\n"

            prompt_text += """
YOUR TASK:

Create a comprehensive and searchable
description of the provided content.

Include:

1. Important facts, numbers, names and data points
2. Main topics and concepts
3. Important information from tables
4. What questions this content could answer
5. Description of images, charts and diagrams
6. Important visual patterns or relationships
7. Alternative keywords users might search for

For images:

- Describe what is visible
- Explain charts and diagrams
- Extract useful text if possible
- Identify relationships between visual elements
- Mention important labels, numbers and patterns

Make the description detailed and useful
for semantic search.

SEARCHABLE DESCRIPTION:
"""

            message_content = [{"type": "text", "text": prompt_text}]

            for image_base64 in images:
                message_content.append(
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}",
                        },
                    }
                )

            response = self._llm.invoke([HumanMessage(content=message_content)])

            if hasattr(response, "content"):
                return response.content

            return str(response)

        except Exception as exc:
            print(f"AI summary failed: {exc}")
            return f"{text[:500]}..."

    def enrich(
        self,
        chunks,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> list[Document]:
        print("Processing chunks with Ollama Vision...")

        langchain_documents = []
        total_chunks = len(chunks)

        for i, chunk in enumerate(chunks):
            current_chunk = i + 1
            print(f"\nProcessing chunk {current_chunk}/{total_chunks}")

            content_data = separate_content_types(chunk)

            print(f"   Types found: {content_data['types']}")
            print(f"   Tables: {len(content_data['tables'])}")
            print(f"   Images: {len(content_data['images'])}")

            if content_data["tables"] or content_data["images"]:
                print("   Creating multimodal AI summary...")
                enhanced_content = self.create_ai_enhanced_summary(
                    text=content_data["text"],
                    tables=content_data["tables"],
                    images=content_data["images"],
                )
            else:
                print("   No tables/images - using original text")
                enhanced_content = content_data["text"]

            doc = Document(
                page_content=enhanced_content,
                metadata={
                    "original_content": json.dumps(
                        {
                            "raw_text": content_data["text"],
                            "tables_html": content_data["tables"],
                            "images_base64": content_data["images"],
                        }
                    ),
                    "content_types": content_data["types"],
                    "has_tables": len(content_data["tables"]) > 0,
                    "has_images": len(content_data["images"]) > 0,
                },
            )

            langchain_documents.append(doc)
            print("   Chunk processed successfully")

            if on_progress:
                on_progress(current_chunk, total_chunks)

        print(f"\nProcessed {len(langchain_documents)} chunks")
        return langchain_documents
