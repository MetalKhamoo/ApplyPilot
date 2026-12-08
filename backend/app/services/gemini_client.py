"""Thin Gemini client. Optional: everything works without GEMINI_API_KEY.

All other modules must go through this file to reach the LLM.
"""

from __future__ import annotations

import logging

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class GeminiNotConfigured(RuntimeError):
    pass


def is_configured() -> bool:
    return bool(get_settings().gemini_api_key.strip())


def generate_json(system_instruction: str, user_content: str, timeout_seconds: int = 45) -> str:
    """Call Gemini and return the raw JSON text. Raises GeminiNotConfigured if no key is set."""
    settings = get_settings()
    if not is_configured():
        raise GeminiNotConfigured("GEMINI_API_KEY is not set")

    from google import genai  # imported lazily so the app runs without the SDK being used
    from google.genai import types

    client = genai.Client(
        api_key=settings.gemini_api_key.strip(),
        http_options=types.HttpOptions(timeout=timeout_seconds * 1000),
    )
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=user_content,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            temperature=0,
        ),
    )
    return response.text or ""
