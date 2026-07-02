"""Agent 3: Question Generator — Creates personalized interview questions using LangChain."""

import json
import logging
import re
from typing import Any

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate

from models.schemas import QuestionGeneratorOutput
from services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)


class QuestionGenerator:
    """Generates exactly 8 interview questions tailored to candidate + JD."""

    def __init__(self, gemini: GeminiService | None = None):
        self.gemini = gemini or GeminiService(temperature=0.4)
        self.parser = PydanticOutputParser(pydantic_object=QuestionGeneratorOutput)
        self.prompt = PromptTemplate(
            template="""You are an expert technical interviewer for HireFlow AI.

Generate personalized interview questions for this candidate and role.
Return ONLY valid JSON — no markdown fences, no explanations.

{format_instructions}

Strict Rules:
- Generate exactly 3 technical questions relevant to the required skills.
- Generate exactly 2 problem-solving questions testing analytical thinking.
- Generate exactly 2 behavioral questions using STAR format prompts.
- Generate exactly 1 project discussion question about their past work.
- Each question must be specific, not generic.
- Tailor questions to the candidate's matched/missing skills.

JOB DATA:
{job_data}

CANDIDATE PROFILE:
{candidate_data}""",
            input_variables=["job_data", "candidate_data"],
            partial_variables={
                "format_instructions": self.parser.get_format_instructions()
            },
        )

    def generate(self, job_data: dict[str, Any], candidate_data: dict[str, Any]) -> dict[str, Any]:
        """Generate 8 interview questions. Returns structured question set."""
        raw = ""
        try:
            chain = self.prompt | self.gemini.llm
            response = chain.invoke({
                "job_data": json.dumps(job_data, indent=2, default=str),
                "candidate_data": json.dumps(candidate_data, indent=2, default=str),
            })
            raw = response.content if hasattr(response, "content") else str(response)

            cleaned = _strip_markdown_fences(raw)
            parsed = self.parser.parse(cleaned)
            data = parsed.model_dump()

            total = (
                len(data.get("technical", []))
                + len(data.get("problem_solving", []))
                + len(data.get("behavioral", []))
                + len(data.get("project", []))
            )
            logger.info("Generated %d interview questions", total)
            return {"success": True, "data": data}

        except GeminiServiceError as exc:
            logger.error("Gemini error in question generator: %s", exc)
            return {"success": False, "error": str(exc)}
        except Exception as exc:
            logger.error("Question generation failed: %s", exc)
            return {
                "success": False,
                "error": f"Question generation failed: {exc}",
                "raw_response": raw,
            }


def _strip_markdown_fences(text: str) -> str:
    return re.sub(r"```(?:json)?\s*|\s*```", "", text).strip()