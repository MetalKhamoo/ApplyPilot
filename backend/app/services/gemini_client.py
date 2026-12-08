"""Thin Gemini client. Optional: everything works without GEMINI_API_KEY.

All other modules must go through this file to reach the Gemini API.
Verified against official google-genai docs:
  * Embeddings: client.models.embed_content(model='gemini-embedding-001', contents=[...],
                config=types.EmbedContentConfig(output_dimensionality=768))
"""

from __future__ import annotations

import logging
import time
from typing import Callable

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class GeminiNotConfigured(RuntimeError):
    pass


class GeminiRateLimitError(RuntimeError):
    pass


def is_configured() -> bool:
    return bool(get_settings().gemini_api_key.strip())


def embedding_model_name() -> str:
    return get_settings().gemini_embedding_model.strip() or "gemini-embedding-001"


def generate_json(system_instruction: str, user_content: str, timeout_seconds: int = 45) -> str:
    """Call Gemini and return raw JSON text. Raises GeminiNotConfigured if no key is set."""
    settings = get_settings()
    if not is_configured():
        raise GeminiNotConfigured("GEMINI_API_KEY is not set")

    from google import genai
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


def _is_rate_limit_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return "429" in text or "resource_exhausted" in text or "rate limit" in text or "quota" in text


def _call_embed_batch(
    batch: list[str],
    *,
    api_key: str,
    model: str,
    dimensionality: int,
    timeout_seconds: int,
) -> list[list[float]]:
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_seconds * 1000),
    )
    response = client.models.embed_content(
        model=model,
        contents=batch,
        config=types.EmbedContentConfig(output_dimensionality=dimensionality),
    )
    vectors: list[list[float]] = []
    for emb in response.embeddings or []:
        vectors.append([float(x) for x in (emb.values or [])])
    if len(vectors) != len(batch):
        raise RuntimeError(f"Expected {len(batch)} embeddings, got {len(vectors)}")
    return vectors


def embed_texts(
    texts: list[str],
    *,
    batch_size: int = 20,
    delay_seconds: float = 0.5,
    max_retries: int = 4,
    timeout_seconds: int = 30,
    sleep_fn: Callable[[float], None] = time.sleep,
    _batch_fn: Callable[..., list[list[float]]] | None = None,
) -> list[list[float]]:
    """Embed a list of texts in rate-limit-safe batches with backoff retry on 429 errors."""
    if not texts:
        return []
    settings = get_settings()
    if not is_configured():
        raise GeminiNotConfigured("GEMINI_API_KEY is not set")

    api_key = settings.gemini_api_key.strip()
    model = embedding_model_name()
    dim = settings.gemini_embedding_dim
    caller = _batch_fn or _call_embed_batch

    all_vectors: list[list[float]] = []
    # Truncate each text conservatively to stay well under gemini-embedding-001's 2,048-token limit
    safe_texts = [(t or "").strip()[:6000] or "empty" for t in texts]

    for start in range(0, len(safe_texts), max(1, batch_size)):
        batch = safe_texts[start : start + max(1, batch_size)]
        if start > 0 and delay_seconds > 0:
            sleep_fn(delay_seconds)

        last_exc: Exception | None = None
        for attempt in range(max_retries):
            try:
                vecs = caller(
                    batch,
                    api_key=api_key,
                    model=model,
                    dimensionality=dim,
                    timeout_seconds=timeout_seconds,
                )
                all_vectors.extend(vecs)
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                if _is_rate_limit_error(exc) and attempt < max_retries - 1:
                    backoff = min(1.0 * (2**attempt), 16.0)
                    logger.warning("Gemini embed 429/rate-limit (attempt %d); backing off %.1fs", attempt + 1, backoff)
                    sleep_fn(backoff)
                    continue
                break

        if last_exc is not None:
            if _is_rate_limit_error(last_exc):
                raise GeminiRateLimitError(str(last_exc)) from last_exc
            raise last_exc

    return all_vectors
