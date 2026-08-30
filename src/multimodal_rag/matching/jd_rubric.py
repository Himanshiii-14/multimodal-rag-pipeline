from dataclasses import asdict, dataclass, field
from typing import Any

from langchain_ollama import ChatOllama

from multimodal_rag.config import Settings

DEFAULT_CANDIDATE_RUBRIC = [
    {
        "id": "skills_match",
        "name": "Skills match",
        "weight": 0.30,
        "description": "Overlap between JD required skills and candidate skills",
    },
    {
        "id": "experience_fit",
        "name": "Experience fit",
        "weight": 0.25,
        "description": "Years of relevant PROFESSIONAL work experience vs JD (never count education years; use current date for present/current)",
    },
    {
        "id": "role_relevance",
        "name": "Role relevance",
        "weight": 0.20,
        "description": "How closely past roles match the JD title/responsibilities",
    },
    {
        "id": "education",
        "name": "Education",
        "weight": 0.10,
        "description": "Education level / institute fit vs JD",
    },
    {
        "id": "domain_strength",
        "name": "Domain strength",
        "weight": 0.15,
        "description": "Domain projects, GenAI/backend depth, measurable impact",
    },
]


JD_MATCH_PROMPT = """You are a hiring assistant scoring candidates against a Job Description (JD) using a fixed rubric.

TODAY'S DATE: {today}

DATE / EXPERIENCE RULES (STRICT):
- "Years of experience" = PROFESSIONAL work only (jobs, internships). NEVER include education years.
- Do NOT add B.Tech/college duration (e.g. 2020-2024) into years_experience_estimate.
- Treat "Present", "Current", "Till date", "Ongoing" as ending on TODAY'S DATE.
- Compute each role from start→end (or TODAY), sum only roles. Use decimal years (e.g. Mar 2025 to Aug 2026 ≈ 1.42).
- If only years are given for a job (2024-2026), use year boundaries for that job only.
- Education is scored only under the "education" criterion, not under experience_fit.

RUBRIC (score each criterion 0-10):
{rubric_text}

Return ONLY valid JSON:
{{
  "recommendation": "<best candidate name or 'tie'>",
  "summary": "<short overall comparison>",
  "candidates": [
    {{
      "name": "<candidate name>",
      "total_score": <float 0-10 weighted>,
      "years_experience_estimate": <float or null>,
      "criteria": [
        {{"id": "<criterion_id>", "score": <0-10>, "rationale": "<short>"}}
      ],
      "strengths": ["..."],
      "gaps": ["..."]
    }}
  ]
}}

JOB DESCRIPTION:
{job_description}

CANDIDATE CONTEXT FROM DOCUMENTS:
{context}

CROSS-CANDIDATE SAFETY:
- Each chunk Source filename belongs to one candidate only.
- Never mix employers/dates/CPI/skills across candidates.
- years_experience_estimate must come only from that candidate's own work roles.

USER QUESTION:
{question}
"""


@dataclass
class CriterionScore:
    id: str
    score: float
    rationale: str = ""


@dataclass
class CandidateRubricResult:
    name: str
    total_score: float
    years_experience_estimate: float | None = None
    criteria: list[CriterionScore] = field(default_factory=list)
    strengths: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)


@dataclass
class JDMatchResult:
    recommendation: str
    summary: str
    candidates: list[CandidateRubricResult] = field(default_factory=list)
    rubric: list[dict[str, Any]] = field(default_factory=list)
    raw_response: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_markdown(self) -> str:
        lines = [
            f"**Recommendation:** {self.recommendation}",
            "",
            self.summary,
            "",
            "### Rubric scores",
        ]
        for candidate in self.candidates:
            years = (
                f"{candidate.years_experience_estimate:.2f} yrs"
                if candidate.years_experience_estimate is not None
                else "n/a"
            )
            lines.append(
                f"- **{candidate.name}** — total **{candidate.total_score:.1f}/10** "
                f"(experience estimate: {years})"
            )
            for criterion in candidate.criteria:
                lines.append(f"  - {criterion.id}: {criterion.score}/10 — {criterion.rationale}")
            if candidate.strengths:
                lines.append(f"  - Strengths: {', '.join(candidate.strengths)}")
            if candidate.gaps:
                lines.append(f"  - Gaps: {', '.join(candidate.gaps)}")
        return "\n".join(lines)


class JDRubricMatcher:
    """Score candidates against a JD using a weighted rubric (Strategy-friendly)."""

    def __init__(
        self,
        settings: Settings | None = None,
        rubric: list[dict[str, Any]] | None = None,
    ):
        self.settings = settings or Settings()
        self.rubric = rubric or DEFAULT_CANDIDATE_RUBRIC
        self._llm = ChatOllama(
            model=self.settings.answer_model,
            temperature=self.settings.answer_temperature,
        )

    def match(
        self,
        question: str,
        job_description: str,
        context: str,
        today: str,
    ) -> JDMatchResult:
        rubric_text = "\n".join(
            f"- {item['id']} ({item['weight'] * 100:.0f}%): {item['description']}"
            for item in self.rubric
        )
        prompt = JD_MATCH_PROMPT.format(
            today=today,
            rubric_text=rubric_text,
            job_description=job_description,
            context=context,
            question=question,
        )
        response = self._llm.invoke(prompt)
        raw = response.content if hasattr(response, "content") else str(response)
        return self._parse(raw)

    def _parse(self, raw: str) -> JDMatchResult:
        import json
        import re

        text = raw.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)

        try:
            data = json.loads(text)
            candidates = []
            for item in data.get("candidates", []):
                criteria = [
                    CriterionScore(
                        id=c.get("id", ""),
                        score=float(c.get("score", 0)),
                        rationale=str(c.get("rationale", "")),
                    )
                    for c in item.get("criteria", [])
                ]
                years = item.get("years_experience_estimate")
                candidates.append(
                    CandidateRubricResult(
                        name=str(item.get("name", "Unknown")),
                        total_score=float(item.get("total_score", 0)),
                        years_experience_estimate=float(years) if years is not None else None,
                        criteria=criteria,
                        strengths=list(item.get("strengths", [])),
                        gaps=list(item.get("gaps", [])),
                    )
                )
            return JDMatchResult(
                recommendation=str(data.get("recommendation", "")),
                summary=str(data.get("summary", "")),
                candidates=candidates,
                rubric=self.rubric,
                raw_response=raw,
            )
        except (json.JSONDecodeError, TypeError, ValueError, KeyError):
            return JDMatchResult(
                recommendation="unavailable",
                summary="Could not parse rubric scoring response.",
                candidates=[],
                rubric=self.rubric,
                raw_response=raw,
            )
