"""Agent 2: Resume Screener — Matches resumes against parsed JDs using LangChain."""

import json
import logging
import re
from typing import Any

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate

from models.schemas import ResumeScreenerOutput
from services.gemini_service import GeminiService, GeminiServiceError
from utils.document_extractor import extract_text_from_file

logger = logging.getLogger(__name__)


class ResumeScreener:
    """Screens a candidate resume against a parsed job description."""

    def __init__(self, gemini: GeminiService | None = None):
        self.gemini = gemini or GeminiService(temperature=0.2)
        self.parser = PydanticOutputParser(pydantic_object=ResumeScreenerOutput)
        self.prompt = PromptTemplate(
            template="""You are an expert technical recruiter for HireFlow AI.

Evaluate the candidate's resume against the job description below.
Return ONLY valid JSON — no markdown fences, no explanations.

{format_instructions}

Rules:
- match_score must be an integer from 0 to 100.
- matched_skills: list only skills clearly present in the resume.
- missing_skills: list required skills absent from the resume.
- recommendation must be one of: strong_yes, yes, maybe, no.
- Extract candidate_name from the resume header.
- Extract email if visible in the resume, otherwise use empty string.

JOB DESCRIPTION:
{job_data}

CANDIDATE RESUME:
{resume_text}""",
            input_variables=["job_data", "resume_text"],
            partial_variables={
                "format_instructions": self.parser.get_format_instructions()
            },
        )

    def screen(self, resume_path: str, job_data: dict[str, Any]) -> dict[str, Any]:
        """Screen a resume file against job data. Returns structured screening result."""
        raw = ""
        try:
            resume_text = extract_text_from_file(resume_path)

            # Build and execute the LangChain chain
            chain = self.prompt | self.gemini.llm
            response = chain.invoke({
                "job_data": json.dumps(job_data, indent=2, default=str),
                "resume_text": resume_text,
            })
            raw = response.content if hasattr(response, "content") else str(response)

            cleaned = _strip_markdown_fences(raw)
            parsed = self.parser.parse(cleaned)
            data = parsed.model_dump()

            logger.info(
                "Resume screened: %s — score %d",
                data.get("candidate_name"),
                data.get("match_score", 0),
            )
            return {"success": True, "data": data}

        except GeminiServiceError as exc:
            logger.error("Gemini error in resume screener: %s", exc)
            return {"success": False, "error": str(exc)}
        except Exception as exc:
            logger.error("Resume screening failed: %s", exc)
            return {
                "success": False,
                "error": f"Resume screening failed: {exc}",
                "raw_response": raw,
            }


def _strip_markdown_fences(text: str) -> str:
    return re.sub(r"```(?:json)?\s*|\s*```", "", text).strip()