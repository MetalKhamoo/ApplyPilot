"""Adzuna Job Search API connector.

Official endpoint (requires ADZUNA_APP_ID and ADZUNA_APP_KEY):
    GET https://api.adzuna.com/v1/api/jobs/{country}/search/{page}?app_id=...&app_key=...
Default country code: 'in' (India), configurable via ADZUNA_COUNTRY.
"""

from __future__ import annotations

import re

from app.core.config import get_settings
from app.services.connectors.base import (
    BaseConnector,
    ConnectorStatus,
    NormalizedJob,
    normalize_work_mode,
    parse_iso_datetime,
)
from app.services.html_sanitizer import sanitize_job_html, sanitize_short_text
from app.services.http_client import SafeHttpClient

_COUNTRY_RE = re.compile(r"^[a-z]{2}$")


def _format_adzuna_salary(item: dict) -> str | None:
    low, high = item.get("salary_min"), item.get("salary_max")
    if low is None and high is None:
        return None
    parts = [f"{int(round(v)):,}" for v in (low, high) if isinstance(v, (int, float))]
    if not parts:
        return None
    text = " - ".join(parts)
    if str(item.get("salary_is_predicted") or "0") == "1":
        text += " (estimated)"
    return text


class AdzunaConnector(BaseConnector):
    source_name = "adzuna"
    display_name = "Adzuna"
    allowed_hosts = {"api.adzuna.com"}
    requires_board_slug = False

    def __init__(self, http_client: SafeHttpClient | None = None) -> None:
        self.http = http_client or SafeHttpClient(self.allowed_hosts)

    def _credentials(self) -> tuple[str, str, str]:
        settings = get_settings()
        country = settings.adzuna_country.strip().lower() or "in"
        if not _COUNTRY_RE.match(country):
            country = "in"
        return settings.adzuna_app_id.strip(), settings.adzuna_app_key.strip(), country

    def get_status(self) -> ConnectorStatus:
        app_id, app_key, country = self._credentials()
        if not app_id or not app_key:
            return ConnectorStatus(
                source_name=self.source_name,
                display_name=self.display_name,
                status="not_configured",
                reason="Set ADZUNA_APP_ID and ADZUNA_APP_KEY in .env to enable Adzuna discovery.",
                requires_board_slug=False,
            )
        return ConnectorStatus(
            source_name=self.source_name,
            display_name=self.display_name,
            status="active",
            reason=f"Adzuna API configured (country: {country})",
            requires_board_slug=False,
        )

    def fetch_jobs(
        self,
        *,
        board_slug: str | None = None,
        company_name: str | None = None,
        query: str | None = None,
        location: str | None = None,
        max_results: int = 30,
    ) -> list[NormalizedJob]:
        app_id, app_key, country = self._credentials()
        if not app_id or not app_key:
            return []

        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
        params: dict[str, object] = {
            "app_id": app_id,
            "app_key": app_key,
            "results_per_page": max(1, min(max_results, 50)),
            "sort_by": "date",
        }
        if query and query.strip():
            params["what"] = query.strip()[:120]
        if location and location.strip():
            params["where"] = location.strip()[:120]

        payload = self.http.get_json(url, params=params)
        raw_jobs = payload.get("results") if isinstance(payload, dict) else []
        if not isinstance(raw_jobs, list):
            return []

        results: list[NormalizedJob] = []
        for item in raw_jobs[:max_results]:
            if not isinstance(item, dict):
                continue
            job_id = str(item.get("id") or "").strip()
            title = sanitize_short_text(item.get("title"))
            app_url = str(item.get("redirect_url") or "").strip()
            if not job_id or not title or not app_url:
                continue

            comp_obj = item.get("company")
            comp_name = sanitize_short_text(comp_obj.get("display_name")) if isinstance(comp_obj, dict) else ""
            loc_obj = item.get("location")
            loc_name = sanitize_short_text(loc_obj.get("display_name")) if isinstance(loc_obj, dict) else ""
            emp_type = sanitize_short_text(item.get("contract_time") or item.get("contract_type"), 80) or None

            results.append(
                NormalizedJob(
                    source=self.source_name,
                    source_job_id=job_id,
                    title=title,
                    company_name=comp_name or "Unknown",
                    location=loc_name or None,
                    work_mode=normalize_work_mode(loc_name) or normalize_work_mode(title),
                    employment_type=emp_type,
                    salary_stipend=_format_adzuna_salary(item),
                    description=sanitize_job_html(item.get("description")),
                    date_posted=parse_iso_datetime(item.get("created")),
                    application_url=app_url[:1024],
                    raw_payload={"id": job_id, "country": country},
                )
            )
        return results
