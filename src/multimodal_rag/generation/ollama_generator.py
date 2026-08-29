from langchain_ollama import ChatOllama

from multimodal_rag.config import Settings

DEFAULT_ANSWER_PROMPT = """You are a helpful assistant answering questions based on retrieved document context.

Use ONLY the provided context to answer the question.
If the context does not contain enough information, say you do not know.

When context comes from multiple source documents, compare and contrast them explicitly.
Name which source each fact comes from using the source filename shown in the chunk header.
If the user asks to compare documents, structure your answer by document and highlight similarities and differences.

CONTEXT:
{context}

QUESTION:
{question}

ANSWER:
"""


class OllamaAnswerGenerator:
    """Generate answers using Ollama chat models."""

    def __init__(
        self,
        settings: Settings | None = None,
        prompt_template: str = DEFAULT_ANSWER_PROMPT,
    ):
        self.settings = settings or Settings()
        self.prompt_template = prompt_template
        self._llm = ChatOllama(
            model=self.settings.answer_model,
            temperature=self.settings.answer_temperature,
        )

    @property
    def prompt_version(self) -> str:
        return "v1"

    def generate(self, question: str, context: str) -> str:
        prompt = self.prompt_template.format(question=question, context=context)
        response = self._llm.invoke(prompt)

        if hasattr(response, "content"):
            return response.content

        return str(response)
