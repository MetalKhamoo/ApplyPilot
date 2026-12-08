"""Ashby Public Job Board API connector.

Official endpoint (public, no auth):
    GET https://api.ashbyhq.com/posting-api/job-board/{job_board_name}?includeCompensation=true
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


class AshbyConnector(BaseConnector):
    source_name = "ashby"
    display_name = "Ashby"
    allowed_hosts = {"api.ashbyhq.com"}
    requires_board_slug = True

    def __init__(self, http_client: SafeHttpClient | None = None) -> None:
        self.http = http_client or SafeHttpClient(self.allowed_hosts)

    def get_status(self) -> ConnectorStatus:
        return ConnectorStatus(
            source_name=self.source_name,
            display_name=self.display_name,
            status="active",
            reason="Public Ashby Job Board API (add companies to your watchlist to fetch)",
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
            raise ValueError("Invalid Ashby job board name")

        url = f"https://api.ashbyhq.com/posting-api/job-board/{quote(slug, safe='')}"
        payload = self.http.get_json(url, params={"includeCompensation": "true"})
        raw_jobs = payload.get("jobs") if isinstance(payload, dict) else []
        if not isinstance(raw_jobs, list):
            return []

        results: list[NormalizedJob] = []
        for item in raw_jobs[:max_results]:
            if not isinstance(item, dict):
                continue
            if item.get("isListed") is False:
                continue

            app_url = str(item.get("applyUrl") or item.get("jobUrl") or "").strip()
            job_id = str(item.get("id") or item.get("jobUrl") or app_url).strip()
            title = sanitize_short_text(item.get("title"))
            if not job_id or not title or not app_url:
                continue

            loc_name = sanitize_short_text(item.get("location"))
            work_mode = normalize_work_mode(item.get("workplaceType"))
            if not work_mode and item.get("isRemote") is True:
                work_mode = "remote"
            if not work_mode:
                work_mode = normalize_work_mode(loc_name)

            comp = item.get("compensation") if isinstance(item.get("compensation"), dict) else {}
            salary = sanitize_short_text(
                comp.get("compensationTierSummary") or comp.get("scrapeableCompensationSalarySummary"),
                255,
            ) or None

            results.append(
                NormalizedJob(
                    source=self.source_name,
                    source_job_id=job_id[:255],
                    title=title,
                    company_name=sanitize_short_text(company_name or slug),
                    location=loc_name or None,
                    work_mode=work_mode,
                    employment_type=sanitize_short_text(item.get("employmentType"), 80) or None,
                    salary_stipend=salary,
                    description=sanitize_job_html(item.get("descriptionHtml") or item.get("descriptionPlain")),
                    date_posted=parse_iso_datetime(item.get("publishedAt")),
                    application_url=app_url[:1024],
                    raw_payload={"jobUrl": item.get("jobUrl"), "department": item.get("department"), "board_slug": slug},
                )
            )
        return results
