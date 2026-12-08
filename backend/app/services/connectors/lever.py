"""Lever Postings API connector.

Official endpoint (public, no auth):
    GET https://api.lever.co/v0/postings/{company}?mode=json
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import quote

from app.services.connectors.base import (
    BaseConnector,
    ConnectorStatus,
    NormalizedJob,
    normalize_work_mode,
)
from app.services.html_sanitizer import sanitize_job_html, sanitize_short_text
from app.services.http_client import SafeHttpClient

_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


def _format_salary_range(salary: object) -> str | None:
    if not isinstance(salary, dict):
        return None
    low, high = salary.get("min"), salary.get("max")
    currency = str(salary.get("currency") or "").strip()
    if low is None and high is None:
        return None
    parts = [str(v) for v in (low, high) if v is not None]
    text = " - ".join(parts)
    return f"{currency} {text}".strip() if currency else text


class LeverConnector(BaseConnector):
    source_name = "lever"
    display_name = "Lever"
    allowed_hosts = {"api.lever.co"}
    requires_board_slug = True

    def __init__(self, http_client: SafeHttpClient | None = None) -> None:
        self.http = http_client or SafeHttpClient(self.allowed_hosts)

    def get_status(self) -> ConnectorStatus:
        return ConnectorStatus(
            source_name=self.source_name,
            display_name=self.display_name,
            status="active",
            reason="Public Lever Postings API (add companies to your watchlist to fetch)",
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
            raise ValueError("Invalid Lever company slug")

        url = f"https://api.lever.co/v0/postings/{quote(slug, safe='')}"
        payload = self.http.get_json(url, params={"mode": "json"})
        if not isinstance(payload, list):
            return []

        results: list[NormalizedJob] = []
        for item in payload[:max_results]:
            if not isinstance(item, dict):
                continue
            job_id = str(item.get("id") or "").strip()
            title = sanitize_short_text(item.get("text"))
            app_url = str(item.get("applyUrl") or item.get("hostedUrl") or "").strip()
            if not job_id or not title or not app_url:
                continue

            cats = item.get("categories") if isinstance(item.get("categories"), dict) else {}
            loc_name = sanitize_short_text(cats.get("location"))
            if not loc_name and isinstance(cats.get("allLocations"), list):
                loc_name = sanitize_short_text(", ".join(str(x) for x in cats["allLocations"] if x))
            commitment = sanitize_short_text(cats.get("commitment"), 80) or None
            work_mode = normalize_work_mode(item.get("workplaceType")) or normalize_work_mode(loc_name)

            desc_parts = []
            body = sanitize_job_html(item.get("descriptionHtml") or item.get("description"))
            if body:
                desc_parts.append(body)
            for section in item.get("lists") or []:
                if not isinstance(section, dict):
                    continue
                heading = sanitize_short_text(section.get("text"))
                content = sanitize_job_html(section.get("content"))
                if heading or content:
                    desc_parts.append(f"{heading}\n{content}".strip())
            additional = sanitize_job_html(item.get("additional"))
            if additional:
                desc_parts.append(additional)

            created_ms = item.get("createdAt")
            date_posted = (
                datetime.fromtimestamp(created_ms / 1000.0, tz=timezone.utc)
                if isinstance(created_ms, (int, float)) and created_ms > 0
                else None
            )

            results.append(
                NormalizedJob(
                    source=self.source_name,
                    source_job_id=job_id,
                    title=title,
                    company_name=sanitize_short_text(company_name or slug),
                    location=loc_name or None,
                    work_mode=work_mode,
                    employment_type=commitment,
                    salary_stipend=_format_salary_range(item.get("salaryRange")),
                    description="\n\n".join(desc_parts),
                    date_posted=date_posted,
                    application_url=app_url[:1024],
                    raw_payload={"id": job_id, "hostedUrl": item.get("hostedUrl"), "board_slug": slug},
                )
            )
        return results
