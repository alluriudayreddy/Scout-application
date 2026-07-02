"""Agent 6: AI Interviewer — Conducts voice-style interviews with conversation memory."""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)


class InterviewSession:
    """Holds state for an active interview session."""

    def __init__(
        self,
        session_id: str,
        candidate_data: dict[str, Any],
        job_data: dict[str, Any],
        questions: list[str],
    ):
        self.session_id = session_id
        self.candidate_data = candidate_data
        self.job_data = job_data
        self.questions = questions
        self.current_index: int = 0
        self.transcript: list[dict[str, str]] = []
        self.messages: list = []
        self.started_at: str = datetime.now(timezone.utc).isoformat()
        self.completed_at: Optional[str] = None
        self.status: str = "in_progress"

    def is_complete(self) -> bool:
        return self.current_index >= len(self.questions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "candidate_name": self.candidate_data.get("candidate_name", ""),
            "job_title": self.job_data.get("job_title", ""),
            "total_questions": len(self.questions),
            "current_question_index": self.current_index,
            "transcript": self.transcript,
            "status": self.status,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }


# In-memory session store (production would use Redis)
_sessions: dict[str, InterviewSession] = {}


class AIInterviewer:
    """Conducts AI-powered interviews with conversation memory and transcript generation."""

    SYSTEM_PROMPT = """You are a professional, friendly AI interviewer for HireFlow AI.
You are conducting an interview for the position of {job_title} at {company}.

Guidelines:
- Be professional, warm, and encouraging.
- Listen actively — reference what the candidate said when appropriate.
- Ask follow-up questions if the answer is vague or incomplete (max 1 follow-up per question).
- Keep your responses concise (2-3 sentences before the next question).
- When transitioning between questions, briefly acknowledge the previous answer.
- Do NOT reveal scores or evaluations during the interview.

Candidate: {candidate_name}
Role: {job_title}"""

    def __init__(self, gemini: GeminiService | None = None):
        self.gemini = gemini or GeminiService(temperature=0.5)

    def start_interview(
        self,
        candidate_data: dict[str, Any],
        job_data: dict[str, Any],
        questions: list[str],
    ) -> dict[str, Any]:
        """Start a new interview session. Returns session info and first question."""
        try:
            session_id = uuid4().hex[:12]
            session = InterviewSession(
                session_id=session_id,
                candidate_data=candidate_data,
                job_data=job_data,
                questions=questions,
            )

            # Build system message
            system_msg = self.SYSTEM_PROMPT.format(
                job_title=job_data.get("job_title", "the role"),
                company=job_data.get("company", "the company"),
                candidate_name=candidate_data.get("candidate_name", "the candidate"),
            )
            session.messages.append(SystemMessage(content=system_msg))

            # Generate opening + first question
            opening_prompt = (
                f"Start the interview. Greet {candidate_data.get('candidate_name', 'the candidate')} "
                f"warmly, introduce yourself as the AI interviewer, and ask this first question:\n\n"
                f"Question 1: {questions[0]}"
            )
            session.messages.append(HumanMessage(content=opening_prompt))

            llm = self.gemini.get_llm(temperature=0.5)
            response = llm.invoke(session.messages)
            ai_text = response.content.strip()

            session.messages.append(AIMessage(content=ai_text))
            session.transcript.append({
                "role": "interviewer",
                "text": ai_text,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })

            _sessions[session_id] = session

            logger.info("Interview started: session=%s candidate=%s",
                        session_id, candidate_data.get("candidate_name"))
            return {
                "success": True,
                "data": {
                    "session_id": session_id,
                    "interviewer_message": ai_text,
                    "current_question_index": 0,
                    "total_questions": len(questions),
                    "interview_complete": False,
                },
            }
        except Exception as exc:
            logger.error("Failed to start interview: %s", exc)
            return {"success": False, "error": f"Failed to start interview: {exc}"}

    def process_answer(self, session_id: str, answer_text: str) -> dict[str, Any]:
        """Process a candidate's answer and return next question or wrap up."""
        session = _sessions.get(session_id)
        if not session:
            return {"success": False, "error": "Interview session not found"}

        if session.status == "completed":
            return {"success": False, "error": "Interview already completed"}

        try:
            # Record the candidate's answer
            session.transcript.append({
                "role": "candidate",
                "text": answer_text,
                "question_index": session.current_index,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            session.messages.append(HumanMessage(content=f"Candidate's answer: {answer_text}"))

            # Move to next question
            session.current_index += 1

            if session.is_complete():
                # Generate closing message
                closing_prompt = (
                    "The candidate has answered all questions. "
                    "Thank them for their time, let them know the team will review their responses, "
                    "and wish them well. Keep it brief and warm."
                )
                session.messages.append(HumanMessage(content=closing_prompt))
            else:
                next_q = session.questions[session.current_index]
                transition_prompt = (
                    f"Acknowledge the candidate's answer briefly, then ask:\n\n"
                    f"Question {session.current_index + 1}: {next_q}"
                )
                session.messages.append(HumanMessage(content=transition_prompt))

            llm = self.gemini.get_llm(temperature=0.5)
            response = llm.invoke(session.messages)
            ai_text = response.content.strip()

            session.messages.append(AIMessage(content=ai_text))
            session.transcript.append({
                "role": "interviewer",
                "text": ai_text,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })

            if session.is_complete():
                session.status = "completed"
                session.completed_at = datetime.now(timezone.utc).isoformat()

            return {
                "success": True,
                "data": {
                    "session_id": session_id,
                    "interviewer_message": ai_text,
                    "current_question_index": session.current_index,
                    "total_questions": len(session.questions),
                    "interview_complete": session.is_complete(),
                },
            }
        except Exception as exc:
            logger.error("Error processing answer: %s", exc)
            return {"success": False, "error": f"Failed to process answer: {exc}"}

    def get_transcript(self, session_id: str) -> dict[str, Any]:
        """Return full interview transcript and session details."""
        session = _sessions.get(session_id)
        if not session:
            return {"success": False, "error": "Interview session not found"}

        return {"success": True, "data": session.to_dict()}

    def get_answers(self, session_id: str) -> list[str]:
        """Extract just the candidate's answers from the transcript."""
        session = _sessions.get(session_id)
        if not session:
            return []
        return [
            entry["text"]
            for entry in session.transcript
            if entry["role"] == "candidate"
        ]

    def end_interview(self, session_id: str) -> dict[str, Any]:
        """Force-end an interview session."""
        session = _sessions.get(session_id)
        if not session:
            return {"success": False, "error": "Interview session not found"}

        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc).isoformat()
        return {"success": True, "data": session.to_dict()}
