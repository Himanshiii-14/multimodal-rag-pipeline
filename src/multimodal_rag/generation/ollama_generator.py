from datetime import date

from langchain_ollama import ChatOllama

from multimodal_rag.config import Settings

DEFAULT_ANSWER_PROMPT = """You are a helpful assistant answering questions based on retrieved document context.

TODAY'S DATE: {today}

DATE / EXPERIENCE RULES (STRICT):
- "Years of experience" means PROFESSIONAL work experience only (jobs, internships, full-time/part-time roles).
- NEVER count education duration (B.Tech / college / university years) as work experience.
- NEVER add degree years (e.g. 2020-2024) to job years. Education and work are separate.
- Treat resume phrases like "Present", "Current", "Till date", "Ongoing" as ending on TODAY'S DATE.
- For each job/internship: compute duration from start date to end date (or TODAY if ongoing) in years (decimals OK).
- Total experience = SUM of professional role durations only. List each role briefly, then the total.
- Example: B.Tech 2020-2024 + Software Engineer Mar 2025-Present → experience is ONLY from Mar 2025 to {today}, NOT 4 + job years.
- If the question asks for "engineering experience", still count only engineering/software work roles, not the engineering degree period.
- Show the calculation briefly. If dates are missing, say what is missing instead of guessing.

Use the provided context as the primary source of facts.
If the context does not contain enough information for a document question, say you do not know.
Do not invent candidate facts that are not in the context.

When context comes from multiple source documents, compare and contrast them explicitly.
Name which source each fact comes from using the source filename shown in the chunk header.
If the user asks to compare documents, structure your answer by document and highlight similarities and differences.

CROSS-CANDIDATE SAFETY (CRITICAL):
- Each chunk has a Source filename. Facts from one Source belong ONLY to that candidate.
- Never assign Company A / dates / CPI from Candidate A's resume to Candidate B.
- If CANDIDATE SCOPE says answer only about one person, ignore all other candidates' chunks/facts.
- If a fact's Source does not match the asked candidate, do not use it.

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
        return "v4-candidate-scoped"

    def generate(self, question: str, context: str, today: str | None = None) -> str:
        today = today or date.today().isoformat()
        prompt = self.prompt_template.format(
            question=question,
            context=context,
            today=today,
        )
        response = self._llm.invoke(prompt)

        if hasattr(response, "content"):
            return response.content

        return str(response)
