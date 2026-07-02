"""Agent 7: Scheduler — Decides next hiring step and sends notification emails."""

import json
import logging
import re
from typing import Any

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate

from models.schemas import SchedulerOutput
from services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)


class Scheduler:
    """Decides the next hiring action based on evaluation results."""

    def __init__(self, gemini: GeminiService | None = None):
        self.gemini = gemini or GeminiService(temperature=0.1)
        self.parser = PydanticOutputParser(pydantic_object=SchedulerOutput)
        self.prompt = PromptTemplate(
            template="""You are a senior hiring decision-maker for HireFlow AI.

Based on the interview evaluation, decide the next step for this candidate.
Return ONLY valid JSON — no markdown fences, no explanations.

{format_instructions}

Decision Rules:
- decision must be one of: reject, hr_round, technical_round.
- If overall_score >= 7.0 and recommendation is "strong_hire" or "hire" → technical_round.
- If overall_score >= 5.0 and recommendation is "hire" or "maybe" → hr_round.
- If overall_score < 5.0 or recommendation is "no_hire" → reject.
- priority: "high" for strong candidates, "medium" for average, "low" for borderline.
- Provide a clear, professional reason for the decision.
- next_steps should list 2-4 concrete actions to take.

JOB DETAILS:
{job_data}

CANDIDATE PROFILE:
{candidate_data}

EVALUATION RESULTS:
{evaluation_data}""",
            input_variables=["job_data", "candidate_data", "evaluation_data"],
            partial_variables={
                "format_instructions": self.parser.get_format_instructions()
            },
        )

    def decide(
        self,
        job_data: dict[str, Any],
        candidate_data: dict[str, Any],
        evaluation_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Analyze evaluation and decide next hiring step."""
        raw = ""
        try:
            chain = self.prompt | self.gemini.llm
            response = chain.invoke({
                "job_data": json.dumps(job_data, indent=2, default=str),
                "candidate_data": json.dumps(candidate_data, indent=2, default=str),
                "evaluation_data": json.dumps(evaluation_data, indent=2, default=str),
            })
            raw = response.content if hasattr(response, "content") else str(response)

            cleaned = _strip_markdown_fences(raw)
            parsed = self.parser.parse(cleaned)
            data = parsed.model_dump()

            logger.info(
                "Scheduling decision: %s (priority: %s) for candidate %s",
                data.get("decision"),
                data.get("priority"),
                candidate_data.get("candidate_name"),
            )
            return {"success": True, "data": data}

        except GeminiServiceError as exc:
            logger.error("Gemini error in scheduler: %s", exc)
            return {"success": False, "error": str(exc)}
        except Exception as exc:
            logger.error("Scheduling decision failed: %s", exc)
            return {
                "success": False,
                "error": f"Scheduling decision failed: {exc}",
                "raw_response": raw,
            }


def _strip_markdown_fences(text: str) -> str:
    return re.sub(r"```(?:json)?\s*|\s*```", "", text).strip()
