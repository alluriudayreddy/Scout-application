"""Agent 5: Answer Evaluator — Evaluates interview answers and returns hiring recommendation."""

import json
import logging
import re
from typing import Any

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate

from models.schemas import AnswerEvaluatorOutput
from services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)


class AnswerEvaluator:
    """Evaluates candidate interview answers and provides scoring + recommendation."""

    def __init__(self, gemini: GeminiService | None = None):
        self.gemini = gemini or GeminiService(temperature=0.2)
        self.parser = PydanticOutputParser(pydantic_object=AnswerEvaluatorOutput)
        self.prompt = PromptTemplate(
            template="""You are a senior technical hiring manager for HireFlow AI.

Evaluate the candidate's interview answers thoroughly and fairly.
Return ONLY valid JSON — no markdown fences, no explanations.

{format_instructions}

Evaluation Rules:
- Score each answer from 0 to 10 (10 = exceptional).
- overall_score is the weighted average (technical answers count more).
- technical_score: how well they demonstrated technical competency.
- communication_score: clarity, structure, and articulation of answers.
- problem_solving_score: analytical thinking and approach to problems.
- hiring_recommendation must be one of: strong_hire, hire, maybe, no_hire.
- Be specific in feedback — cite what was good or missing in each answer.
- strengths and weaknesses must reference specific observations.

JOB DETAILS:
{job_data}

CANDIDATE PROFILE:
{candidate_data}

INTERVIEW Q&A:
{qa_pairs}""",
            input_variables=["job_data", "candidate_data", "qa_pairs"],
            partial_variables={
                "format_instructions": self.parser.get_format_instructions()
            },
        )

    def evaluate(
        self,
        questions: list[str],
        answers: list[str],
        job_data: dict[str, Any],
        candidate_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Evaluate interview Q&A pairs. Returns structured evaluation."""
        raw = ""
        try:
            if len(questions) != len(answers):
                return {
                    "success": False,
                    "error": f"Mismatch: {len(questions)} questions but {len(answers)} answers",
                }

            # Build Q&A pairs text
            qa_text = ""
            for i, (q, a) in enumerate(zip(questions, answers), 1):
                qa_text += f"\nQ{i}: {q}\nA{i}: {a}\n"

            # Execute the LangChain chain
            chain = self.prompt | self.gemini.llm
            response = chain.invoke({
                "job_data": json.dumps(job_data, indent=2, default=str),
                "candidate_data": json.dumps(candidate_data, indent=2, default=str),
                "qa_pairs": qa_text,
            })
            raw = response.content if hasattr(response, "content") else str(response)

            cleaned = _strip_markdown_fences(raw)
            parsed = self.parser.parse(cleaned)
            data = parsed.model_dump()

            logger.info(
                "Evaluation complete — overall: %.1f, recommendation: %s",
                data.get("overall_score", 0),
                data.get("hiring_recommendation"),
            )
            return {"success": True, "data": data}

        except GeminiServiceError as exc:
            logger.error("Gemini error in answer evaluator: %s", exc)
            return {"success": False, "error": str(exc)}
        except Exception as exc:
            logger.error("Answer evaluation failed: %s", exc)
            return {
                "success": False,
                "error": f"Answer evaluation failed: {exc}",
                "raw_response": raw,
            }


def _strip_markdown_fences(text: str) -> str:
    return re.sub(r"```(?:json)?\s*|\s*```", "", text).strip()
