"""Gemini LLM service using LangChain ChatGoogleGenerativeAI."""

import logging
import time
from typing import Optional

from langchain_google_genai import ChatGoogleGenerativeAI


from config import Config

logger = logging.getLogger(__name__)


class GeminiServiceError(Exception):
    """Raised when Gemini cannot return a usable response."""
    pass


class GeminiService:
    """Wrapper around ChatGoogleGenerativeAI for all AI agent calls."""

    MAX_RETRIES = 3
    RETRY_DELAY = 2  # base delay in seconds

    def __init__(self, temperature: float = 0.1):
        if not Config.GEMINI_API_KEY:
            raise GeminiServiceError("GEMINI_API_KEY is not configured")
        self.temperature = temperature
        self._default_llm: Optional[ChatGoogleGenerativeAI] = None

    def get_llm(self, temperature: Optional[float] = None) -> ChatGoogleGenerativeAI:
        """Return a ChatGoogleGenerativeAI instance."""
        temp = temperature if temperature is not None else self.temperature
        return ChatGoogleGenerativeAI(
            model=Config.GEMINI_MODEL,
            google_api_key=Config.GEMINI_API_KEY,
            temperature=temp,
        )

    @property
    def llm(self) -> ChatGoogleGenerativeAI:
        """Lazy-loaded default LLM instance."""
        if self._default_llm is None:
            self._default_llm = self.get_llm()
        return self._default_llm

    def generate(self, prompt: str, temperature: Optional[float] = None) -> str:
        """Generate text from a prompt string with retry logic."""
        last_error: Optional[Exception] = None
        for attempt in range(self.MAX_RETRIES):
            try:
                model = self.get_llm(temperature) if temperature is not None else self.llm
                response = model.invoke(prompt)
                content = response.content
                if not content or not str(content).strip():
                    raise GeminiServiceError("Gemini returned an empty response")
                return str(content).strip()
            except GeminiServiceError:
                raise
            except Exception as exc:
                last_error = exc
                error_str = str(exc).lower()
                if "429" in error_str or "exhausted" in error_str or "quota" in error_str:
                    wait_time = self.RETRY_DELAY * (2 ** attempt)
                    logger.warning("Rate limited, retrying in %ds (attempt %d/%d)", wait_time, attempt + 1, self.MAX_RETRIES)
                    time.sleep(wait_time)
                    continue
                # If it's a different error, break and raise
                break

        error_msg = f"Gemini generation failed: {last_error}"
        logger.error(error_msg)
        raise GeminiServiceError(error_msg)
