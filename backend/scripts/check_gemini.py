r"""Tiny connectivity check for GEMINI_API_KEY in .env.

Prints only 'OK' or a sanitized error message. Never prints or logs the API key.
Run from backend/:  .\.venv\Scripts\python.exe scripts\check_gemini.py
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from google import genai  # noqa: E402
from google.genai import types  # noqa: E402

from app.core.config import get_settings  # noqa: E402


def _sanitize(text: str, secret: str) -> str:
    return text.replace(secret, "[REDACTED]") if secret else text


def main() -> int:
    settings = get_settings()
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        print("Error: GEMINI_API_KEY is not set in .env")
        return 1

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=20_000),
        )
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents="Reply with the word OK",
            config=types.GenerateContentConfig(temperature=0),
        )
        reply = (response.text or "").strip()
        if "OK" in reply.upper():
            print("OK")
            return 0
        print(_sanitize(f"Unexpected response: {reply}", api_key))
        return 1
    except Exception as exc:
        print(_sanitize(f"Error: {exc}", api_key))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
