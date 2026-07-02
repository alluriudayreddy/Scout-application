"""Agent 1: JD Parser — Extracts structured data from job descriptions using LangChain."""

import logging
import re
from typing import Any

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate

from models.schemas import JDParserOutput
from services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)


class JDParser:
    """Parses raw job description text into structured JSON using a LangChain chain."""

    def __init__(self, gemini: GeminiService | None = None):
        self.gemini = gemini or GeminiService(temperature=0.1)
        self.parser = PydanticOutputParser(pydantic_object=JDParserOutput)
        self.prompt = PromptTemplate(
            template="""You are an expert HR recruiter for HireFlow AI.

Convert the following job description into structured data.
Return ONLY valid JSON — no markdown fences, no explanations.

{format_instructions}

Rules:
- Use "Unknown" only when the company name is genuinely absent.
- Use "Not specified" only when education or experience is absent.
- Keep required_skills as short skill names (e.g. "Python", "React"), not sentences.
- Keep responsibilities as concise action statements.
- role_level must be one of: junior, mid, senior, lead, not_specified.

Job Description:
{jd_text}""",
            input_variables=["jd_text"],
            partial_variables={
                "format_instructions": self.parser.get_format_instructions()
            },
        )

    def parse(self, jd_text: str) -> dict[str, Any]:
        """Parse JD text and return structured output dict."""
        raw = ""
        try:
            # Build and execute the LangChain chain
            chain = self.prompt | self.gemini.llm
            response = chain.invoke({"jd_text": jd_text})
            raw = response.content if hasattr(response, "content") else str(response)

            # Clean and parse
            cleaned = _strip_markdown_fences(raw)
            parsed = self.parser.parse(cleaned)
            data = parsed.model_dump()

            _validate_jd_data(data)
            logger.info("JD parsed successfully: %s", data.get("job_title"))
            return {"success": True, "data": data}

        except GeminiServiceError as exc:
            logger.error("Gemini error in JD parser: %s", exc)
            return {"success": False, "error": str(exc)}
        except Exception as exc:
            logger.error("JD parser failed: %s", exc)
            return {
                "success": False,
                "error": f"JD parsing failed: {exc}",
                "raw_response": raw,
            }


def _strip_markdown_fences(text: str) -> str:
    return re.sub(r"```(?:json)?\s*|\s*```", "", text).strip()


def _validate_jd_data(data: dict[str, Any]) -> None:
    for field in ["job_title", "company", "experience_required", "education", "role_level"]:
        if not str(data.get(field, "")).strip():
            raise ValueError(f"JD parser missing required field: {field}")
    for field in ["required_skills", "responsibilities"]:
        value = data.get(field)
        if not isinstance(value, list) or not value:
            raise ValueError(f"JD parser missing required list field: {field}")
