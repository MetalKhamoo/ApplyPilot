"""Safe HTTP client for job discovery connectors.

Enforces:
  * HTTPS only
  * Strict host allowlist per connector
  * Explicit User-Agent
  * Request timeouts
  * Minimum delay between outbound requests (rate limiting)
  * Retries with exponential backoff on 429 / 5xx / transient network errors
"""

from __future__ import annotations

import threading
import time
from typing import Any, Callable
from urllib.parse import urlparse

import httpx

USER_AGENT = "ApplyPilot/0.3 (+personal-job-assistant)"
DEFAULT_TIMEOUT_SECONDS = 15.0
DEFAULT_MIN_DELAY_SECONDS = 0.25
DEFAULT_MAX_RETRIES = 3


class DisallowedHostError(ValueError):
    """Raised if a connector attempts to contact a non-HTTPS or non-allowlisted host."""


class ConnectorRequestError(RuntimeError):
    """Raised when an outbound connector request fails after retries."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class SafeHttpClient:
    """Rate-limited, host-allowlisted HTTPS client for connectors."""

    def __init__(
        self,
        allowed_hosts: set[str],
        *,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        min_delay: float = DEFAULT_MIN_DELAY_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        transport: httpx.BaseTransport | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.allowed_hosts = {h.lower() for h in allowed_hosts}
        self.timeout = timeout
        self.min_delay = min_delay
        self.max_retries = max_retries
        self._transport = transport
        self._sleep = sleep_fn
        self._lock = threading.Lock()
        self._last_request_at = 0.0

    def _validate_url(self, url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme.lower() != "https":
            raise DisallowedHostError(f"Only HTTPS requests are allowed (got scheme '{parsed.scheme}')")
        host = (parsed.hostname or "").lower()
        if host not in self.allowed_hosts:
            raise DisallowedHostError(f"Host '{host}' is not in connector allowlist {sorted(self.allowed_hosts)}")

    def _respect_rate_limit(self) -> None:
        if self.min_delay <= 0:
            return
        with self._lock:
            now = time.monotonic()
            wait = self.min_delay - (now - self._last_request_at)
            if wait > 0:
                self._sleep(wait)
            self._last_request_at = time.monotonic()

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        self._validate_url(url)
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

        last_exc: Exception | None = None
        for attempt in range(self.max_retries):
            self._respect_rate_limit()
            try:
                with httpx.Client(
                    timeout=self.timeout,
                    headers=headers,
                    follow_redirects=False,
                    transport=self._transport,
                ) as client:
                    response = client.get(url, params=params)
                if response.status_code == 200:
                    return response.json()
                if response.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries - 1:
                    retry_after = response.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else (0.5 * (2**attempt))
                    self._sleep(min(delay, 10.0))
                    continue
                raise ConnectorRequestError(
                    f"HTTP {response.status_code} from {urlparse(url).hostname}",
                    status_code=response.status_code,
                )
            except DisallowedHostError:
                raise
            except ConnectorRequestError as exc:
                last_exc = exc
                break
            except (httpx.TimeoutException, httpx.TransportError, ValueError) as exc:
                last_exc = exc
                if attempt < self.max_retries - 1:
                    self._sleep(0.5 * (2**attempt))
                    continue
                break

        raise ConnectorRequestError(f"Request failed: {last_exc}") from last_exc
