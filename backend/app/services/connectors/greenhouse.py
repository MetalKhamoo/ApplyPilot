"""Greenhouse Job Board API connector.

Official endpoint (public, no auth):
    GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true
"""

from __future__ import annotations

import re
from urllib.parse import quote

from app.services.connectors.base import (
    BaseConnector,
    ConnectorStatus,
    NormalizedJob,
    normalize_work_mode,
    parse_iso_datetime,
)
from app.services.html_sanitizer import sanitize_job_html, sanitize_short_text
from app.services.http_client import SafeHttpClient

_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


class GreenhouseConnector(BaseConnector):
    source_name = "greenhouse"
    display_name = "Greenhouse"
    allowed_hosts = {"boards-api.greenhouse.io"}
    requires_board_slug = True

    def __init__(self, http_client: SafeHttpClient | None = None) -> None:
        self.http = http_client or SafeHttpClient(self.allowed_hosts)

    def get_status(self) -> ConnectorStatus:
        return ConnectorStatus(
            source_name=self.source_name,
            display_name=self.display_name,
            status="active",
            reason="Public Greenhouse Job Board API (add companies to your watchlist to fetch)",
            requires_board_slug=True,
        )

    def fetch_jobs(
        self,
        *,
        board_slug: str | None = None,
        company_name: str | None = None,
        query: str | None = None,
        location: str | None = None,
        max_results: int = 100,
    ) -> list[NormalizedJob]:
        slug = (board_slug or "").strip()
        if not slug or not _SLUG_RE.match(slug):
            raise ValueError("Invalid Greenhouse board token")

        url = f"https://boards-api.greenhouse.io/v1/boards/{quote(slug, safe='')}/jobs"
        payload = self.http.get_json(url, params={"content": "true"})
        raw_jobs = payload.get("jobs") if isinstance(payload, dict) else []
        if not isinstance(raw_jobs, list):
            return []

        results: list[NormalizedJob] = []
        for item in raw_jobs[:max_results]:
            if not isinstance(item, dict):
                continue
            job_id = str(item.get("id") or "").strip()
            title = sanitize_short_text(item.get("title"))
            app_url = str(item.get("absolute_url") or "").strip()
            if not job_id or not title or not app_url:
                continue

            loc_obj = item.get("location")
            loc_name = sanitize_short_text(loc_obj.get("name")) if isinstance(loc_obj, dict) else ""
            description = sanitize_job_html(item.get("content"))
            work_mode = normalize_work_mode(loc_name) or normalize_work_mode(title)
            date_posted = parse_iso_datetime(item.get("first_published") or item.get("updated_at"))

            results.append(
                NormalizedJob(
                    source=self.source_name,
                    source_job_id=job_id,
                    title=title,
                    company_name=sanitize_short_text(company_name or slug),
                    location=loc_name or None,
                    work_mode=work_mode,
                    description=description,
                    date_posted=date_posted,
                    application_url=app_url[:1024],
                    raw_payload={
                        "id": item.get("id"),
                        "internal_job_id": item.get("internal_job_id"),
                        "updated_at": item.get("updated_at"),
                        "board_slug": slug,
                    },
                )
            )
        return results
