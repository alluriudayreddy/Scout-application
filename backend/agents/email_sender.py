"""Agent 4: Email Sender — Generates professional HTML emails and sends via Resend API."""

import json
import logging
import re
from typing import Any, Optional

import requests
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate

from config import Config
from models.schemas import EmailGeneratorOutput
from services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)

EMAIL_TYPES = {
    "interview_invitation": "Invite the candidate for an interview",
    "rejection": "Professionally reject the candidate",
    "hr_round": "Invite the candidate for an HR round",
    "technical_round": "Invite the candidate for a technical round",
    "offer": "Extend a job offer to the candidate",
    "followup": "Follow up with the candidate about their application status",
}


class EmailSender:
    """Generates professional HTML emails via LangChain and sends via Resend."""

    def __init__(self, gemini: GeminiService | None = None):
        self.gemini = gemini or GeminiService(temperature=0.3)
        self.parser = PydanticOutputParser(pydantic_object=EmailGeneratorOutput)
        self.prompt = PromptTemplate(
            template="""You are a professional HR email copywriter for HireFlow AI.

Generate a professional HTML email for the following purpose.
Return ONLY valid JSON — no markdown fences, no explanations.

{format_instructions}

Email Type: {email_type}
Purpose: {purpose}

Rules:
- The subject line must be professional and specific to the role.
- The html_body must be a complete, well-formatted HTML email.
- Use inline CSS styles for compatibility with all email clients.
- Include the HireFlow AI brand name in the footer.
- Use a clean, modern design with proper spacing.
- Be warm, professional, and encouraging in tone.
- If scheduling an interview, mention they will receive details separately.

Candidate Details:
{candidate_data}

Job Details:
{job_data}

Additional Context:
{context}""",
            input_variables=["email_type", "purpose", "candidate_data", "job_data", "context"],
            partial_variables={
                "format_instructions": self.parser.get_format_instructions()
            },
        )

    def generate_and_send(
        self,
        email_type: str,
        to_email: str,
        candidate_data: dict[str, Any],
        job_data: dict[str, Any],
        context: str = "",
    ) -> dict[str, Any]:
        """Generate email content via AI and send via Resend. Returns email record."""
        if email_type not in EMAIL_TYPES:
            return {
                "success": False,
                "error": f"Invalid email_type. Must be one of: {list(EMAIL_TYPES.keys())}",
            }

        raw = ""
        try:
            # Generate email content via LangChain chain
            chain = self.prompt | self.gemini.llm
            response = chain.invoke({
                "email_type": email_type,
                "purpose": EMAIL_TYPES[email_type],
                "candidate_data": json.dumps(candidate_data, indent=2, default=str),
                "job_data": json.dumps(job_data, indent=2, default=str),
                "context": context or "No additional context.",
            })
            raw = response.content if hasattr(response, "content") else str(response)

            cleaned = _strip_markdown_fences(raw)
            parsed = self.parser.parse(cleaned)
            email_data = parsed.model_dump()

            # Attempt to send via Resend
            send_result = self._send_via_resend(
                to_email=to_email,
                subject=email_data["subject"],
                html_body=email_data["html_body"],
            )

            logger.info("Email generated [%s] to %s — sent: %s", email_type, to_email, send_result.get("sent"))
            return {
                "success": True,
                "data": {
                    "email_type": email_type,
                    "to_email": to_email,
                    "subject": email_data["subject"],
                    "html_body": email_data["html_body"],
                    "sent": send_result.get("sent", False),
                    "resend_id": send_result.get("resend_id"),
                    "send_error": send_result.get("error"),
                },
            }

        except GeminiServiceError as exc:
            logger.error("Gemini error in email sender: %s", exc)
            return {"success": False, "error": str(exc)}
        except Exception as exc:
            logger.error("Email generation failed: %s", exc)
            return {
                "success": False,
                "error": f"Email generation failed: {exc}",
                "raw_response": raw,
            }

    def _send_via_resend(self, to_email: str, subject: str, html_body: str) -> dict[str, Any]:
        """Send email via Resend API. Gracefully handles missing API key."""
        if not Config.RESEND_API_KEY:
            logger.warning("RESEND_API_KEY not configured — email generated but not sent")
            return {"sent": False, "error": "RESEND_API_KEY not configured"}

        try:
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {Config.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": Config.RESEND_FROM_EMAIL,
                    "to": [to_email],
                    "subject": subject,
                    "html": html_body,
                },
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            return {"sent": True, "resend_id": data.get("id")}
        except requests.RequestException as exc:
            logger.error("Resend API error: %s", exc)
            return {"sent": False, "error": str(exc)}


def _strip_markdown_fences(text: str) -> str:
    return re.sub(r"```(?:json)?\s*|\s*```", "", text).strip()
