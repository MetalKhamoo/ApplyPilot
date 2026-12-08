"""Phase 3 tests: connectors (MOCK/TEST ONLY), dedup, expiry, relevance, HTML sanitization,
disabled connectors, watchlist, reliability tracking, and user isolation.

All mocked connector tests use httpx.MockTransport and are explicitly labelled MOCK/TEST ONLY.
Optional live smoke tests at the bottom are skipped by default unless RUN_LIVE_CONNECTOR_TESTS=1.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.models.job import Job
from app.services import discovery_service
from app.services.connectors import (
    DISABLED_REASON,
    AdzunaConnector,
    AshbyConnector,
    GreenhouseConnector,
    LeverConnector,
    NormalizedJob,
    disabled_connectors,
)
from app.services.html_sanitizer import sanitize_job_html
from app.services.http_client import DisallowedHostError, SafeHttpClient, USER_AGENT


@pytest.fixture(autouse=True)
def reset_env(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "adzuna_app_id", "")
    monkeypatch.setattr(settings, "adzuna_app_key", "")
    monkeypatch.setattr(settings, "adzuna_country", "in")
    limiter.enabled = False
    yield
    limiter.enabled = True


def make_user(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": "Password123", "full_name": "Discovery Tester"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def mock_http(allowed: set[str], handler) -> SafeHttpClient:
    """MOCK/TEST ONLY HTTP client backed by httpx.MockTransport."""
    return SafeHttpClient(
        allowed,
        min_delay=0.0,
        max_retries=3,
        transport=httpx.MockTransport(handler),
        sleep_fn=lambda _: None,
    )


# ------------------------------------------------------------------ HTML sanitization & network safety

def test_html_sanitizer_strips_xss_and_decodes_entities():
    dirty = (
        "&lt;p&gt;Build &lt;b&gt;FastAPI&lt;/b&gt; services.&lt;/p&gt;"
        "<script>alert('xss')</script>"
        "<style>body{display:none}</style>"
        "<iframe src='https://evil.example'>evil</iframe>"
        "<img src=x onerror='steal()'>"
        "<ul><li>Python &amp; SQL</li></ul>"
    )
    clean = sanitize_job_html(dirty)
    assert "Build FastAPI services." in clean
    assert "Python & SQL" in clean
    for bad in ("<script", "alert(", "<iframe", "onerror", "steal(", "<style", "<img"):
        assert bad not in clean


def test_http_client_enforces_https_allowlist_user_agent_and_retries():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((str(request.url), request.headers.get("user-agent")))
        if len(calls) == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(200, json={"ok": True})

    http = mock_http({"boards-api.greenhouse.io"}, handler)
    assert http.get_json("https://boards-api.greenhouse.io/v1/boards/demo/jobs") == {"ok": True}
    assert len(calls) == 2
    assert calls[0][1] == USER_AGENT

    with pytest.raises(DisallowedHostError):
        http.get_json("http://boards-api.greenhouse.io/v1/boards/demo/jobs")
    with pytest.raises(DisallowedHostError):
        http.get_json("https://evil.example.com/v1/boards/demo/jobs")


# ------------------------------------------------------------------ MOCK/TEST ONLY connector tests

def test_greenhouse_connector_mocked():
    """MOCK/TEST ONLY: Greenhouse normalization."""
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "boards-api.greenhouse.io"
        assert request.url.params.get("content") == "true"
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 9001,
                        "title": "Software Engineer Intern",
                        "updated_at": "2026-12-01T10:00:00Z",
                        "location": {"name": "Bengaluru, India (Hybrid)"},
                        "absolute_url": "https://boards.greenhouse.io/acme/jobs/9001",
                        "content": "&lt;p&gt;Work with Python, FastAPI, PostgreSQL.&lt;/p&gt;&lt;script&gt;bad()&lt;/script&gt;",
                    }
                ]
            },
        )

    conn = GreenhouseConnector(mock_http({"boards-api.greenhouse.io"}, handler))
    assert conn.get_status().status == "active"
    jobs = conn.fetch_jobs(board_slug="acme", company_name="Acme Corp")
    assert len(jobs) == 1
    j = jobs[0]
    assert j.source == "greenhouse" and j.source_job_id == "9001"
    assert j.company_name == "Acme Corp"
    assert j.work_mode == "hybrid"
    assert "FastAPI" in j.description and "bad()" not in j.description
    assert j.salary_stipend is None  # not provided by Greenhouse -> stays empty


def test_lever_connector_mocked():
    """MOCK/TEST ONLY: Lever normalization."""
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.lever.co"
        assert request.url.params.get("mode") == "json"
        return httpx.Response(
            200,
            json=[
                {
                    "id": "lev-1",
                    "text": "Backend Developer Intern",
                    "hostedUrl": "https://jobs.lever.co/acme/lev-1",
                    "applyUrl": "https://jobs.lever.co/acme/lev-1/apply",
                    "workplaceType": "remote",
                    "categories": {"location": "Mumbai, India", "commitment": "Internship"},
                    "descriptionHtml": "<p>Build REST APIs with Java and Spring Boot.</p>",
                    "lists": [{"text": "Nice to have", "content": "<li>Docker</li>"}],
                    "createdAt": 1764547200000,
                    "salaryRange": {"min": 40000, "max": 60000, "currency": "INR"},
                }
            ],
        )

    conn = LeverConnector(mock_http({"api.lever.co"}, handler))
    jobs = conn.fetch_jobs(board_slug="acme", company_name="Acme")
    assert len(jobs) == 1
    j = jobs[0]
    assert j.source == "lever" and j.work_mode == "remote"
    assert j.employment_type == "Internship"
    assert j.salary_stipend == "INR 40000 - 60000"
    assert j.date_posted is not None
    assert "Spring Boot" in j.description and "Docker" in j.description


def test_ashby_connector_mocked():
    """MOCK/TEST ONLY: Ashby normalization."""
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.ashbyhq.com"
        return httpx.Response(
            200,
            json={
                "apiVersion": "1",
                "jobs": [
                    {
                        "id": "ash-1",
                        "title": "Graduate Software Engineer",
                        "location": "Pune, India",
                        "isListed": True,
                        "workplaceType": "OnSite",
                        "employmentType": "FullTime",
                        "descriptionHtml": "<p>Use Python and React.</p>",
                        "publishedAt": "2026-12-05T08:00:00Z",
                        "jobUrl": "https://jobs.ashbyhq.com/acme/ash-1",
                        "applyUrl": "https://jobs.ashbyhq.com/acme/ash-1/application",
                        "compensation": {"compensationTierSummary": "INR 12L - 16L"},
                    },
                    {
                        "id": "ash-hidden",
                        "title": "Unlisted Role",
                        "isListed": False,
                        "jobUrl": "https://jobs.ashbyhq.com/acme/ash-hidden",
                    },
                ],
            },
        )

    conn = AshbyConnector(mock_http({"api.ashbyhq.com"}, handler))
    jobs = conn.fetch_jobs(board_slug="acme", company_name="Acme")
    assert len(jobs) == 1
    assert jobs[0].source_job_id == "ash-1"
    assert jobs[0].work_mode == "onsite"
    assert jobs[0].salary_stipend == "INR 12L - 16L"


def test_adzuna_connector_not_configured_and_mocked(monkeypatch):
    """MOCK/TEST ONLY: Adzuna status + India default country normalization."""
    conn_unconf = AdzunaConnector()
    assert conn_unconf.get_status().status == "not_configured"
    assert conn_unconf.fetch_jobs(query="python") == []

    settings = get_settings()
    monkeypatch.setattr(settings, "adzuna_app_id", "test-id")
    monkeypatch.setattr(settings, "adzuna_app_key", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        assert "/v1/api/jobs/in/search/1" in str(request.url)
        return httpx.Response(
            200,
            json={
                "count": 1,
                "results": [
                    {
                        "id": "adz-55",
                        "title": "Python Developer",
                        "description": "FastAPI and PostgreSQL role in Bengaluru.",
                        "company": {"display_name": "India Tech Pvt Ltd"},
                        "location": {"display_name": "Bengaluru, Karnataka"},
                        "salary_min": 600000,
                        "salary_max": 900000,
                        "salary_is_predicted": "0",
                        "created": "2026-12-06T12:00:00Z",
                        "redirect_url": "https://www.adzuna.in/land/ad/55",
                    }
                ],
            },
        )

    conn = AdzunaConnector(mock_http({"api.adzuna.com"}, handler))
    assert conn.get_status().status == "active"
    jobs = conn.fetch_jobs(query="python")
    assert len(jobs) == 1
    assert jobs[0].company_name == "India Tech Pvt Ltd"
    assert jobs[0].salary_stipend == "600,000 - 900,000"


def test_disabled_connectors_return_unavailable_and_make_no_network_calls(monkeypatch):
    def forbidden_client(*args, **kwargs):
        raise AssertionError("Disabled connectors must never open an HTTP client")

    monkeypatch.setattr(httpx, "Client", forbidden_client)
    conns = disabled_connectors()
    assert {c.source_name for c in conns} == {"linkedin", "indeed", "glassdoor", "wellfound"}
    for c in conns:
        st = c.get_status()
        assert st.status == "unavailable"
        assert st.reason == DISABLED_REASON
        assert c.fetch_jobs(query="software engineer") == []


# ------------------------------------------------------------------ dedup, expiry, relevance, isolation

def test_dedup_expiry_freshness_relevance_and_reliability(client: TestClient, db_session: Session, monkeypatch):
    headers = make_user(client, "disc@example.com")

    # Add two watched companies: Acme on Greenhouse and Acme on Lever (for cross-source dedup)
    wl_gh = client.post(
        "/api/companies/watchlist",
        headers=headers,
        json={
            "name": "Acme Tech",
            "source": "greenhouse",
            "board_slug": "acmetech",
            "category": "product",
            "careers_url": "https://acmetech.example.com/careers",
        },
    )
    assert wl_gh.status_code == 201, wl_gh.text
    wl_lev = client.post(
        "/api/companies/watchlist",
        headers=headers,
        json={"name": "Beta SaaS", "source": "lever", "board_slug": "betasaas", "category": "saas"},
    )
    assert wl_lev.status_code == 201

    now = datetime.now(timezone.utc)
    old_date = now - timedelta(days=45)

    gh_batch = [
        NormalizedJob(
            source="greenhouse",
            source_job_id="gh-1",
            title="Software Engineer Intern",
            company_name="Acme Tech",
            location="Mumbai, India",
            work_mode="hybrid",
            description="Required: Python, FastAPI, SQL.\nNice to have:\nDocker",
            date_posted=now - timedelta(days=2),
            application_url="https://boards.greenhouse.io/acmetech/jobs/gh-1",
        ),
        NormalizedJob(
            source="greenhouse",
            source_job_id="gh-senior",
            title="Senior Staff Principal Architect",
            company_name="Acme Tech",
            location="Mumbai, India",
            description="Requires 8+ years of experience with Python.",
            date_posted=old_date,
            application_url="https://boards.greenhouse.io/acmetech/jobs/gh-senior",
        ),
    ]
    lev_batch = [
        # Cross-source duplicate of gh-1 (same normalized company + title + location)
        NormalizedJob(
            source="lever",
            source_job_id="lev-dup",
            title="Software Engineer Intern",
            company_name="Acme Tech",
            location="Mumbai, India",
            description="Python and FastAPI internship.",
            date_posted=now - timedelta(days=1),
            application_url="https://jobs.lever.co/acmetech/lev-dup",
        ),
    ]

    class FakeConn(GreenhouseConnector):
        def __init__(self, src, batch):
            self.source_name = src
            self.display_name = src.title()
            self.batch = batch

        def fetch_jobs(self, **kwargs):
            return list(self.batch)

    fake_conns = {
        "greenhouse": FakeConn("greenhouse", gh_batch),
        "lever": FakeConn("lever", lev_batch),
        "ashby": FakeConn("ashby", []),
        "adzuna": AdzunaConnector(),
        **{c.source_name: c for c in disabled_connectors()},
    }
    monkeypatch.setattr(discovery_service, "all_connectors", lambda: fake_conns)

    # First discovery run
    r1 = client.post("/api/jobs/discover", headers=headers, json={})
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["total_new"] == 3
    assert d1["total_duplicates"] == 1
    assert d1["total_expired"] == 0

    # Active non-duplicate jobs for Acme Tech should be 2 (gh-1 and gh-senior; lev-dup is flagged duplicate)
    acme_company_id = wl_gh.json()["company_id"]
    all_jobs = client.get(f"/api/jobs?company_id={acme_company_id}", headers=headers).json()
    assert all_jobs["total"] == 2
    assert len(all_jobs["search_history"]) == 1
    gh_status = next(s for s in all_jobs["sources"] if s["source_name"] == "greenhouse")
    assert gh_status["success_runs"] == 1 and gh_status["failed_runs"] == 0

    # Relevant-only filter excludes Senior 8+ years role
    rel_jobs = client.get(f"/api/jobs?company_id={acme_company_id}&relevant_only=true", headers=headers).json()
    assert [j["source_job_id"] for j in rel_jobs["items"]] == ["gh-1"]
    assert "Python" in rel_jobs["items"][0]["required_skills"]
    assert "Docker" in rel_jobs["items"][0]["preferred_skills"]

    # Freshness filter (last 7 days) excludes 45-day-old job
    fresh_jobs = client.get(f"/api/jobs?company_id={acme_company_id}&freshness_days=7", headers=headers).json()
    assert [j["source_job_id"] for j in fresh_jobs["items"]] == ["gh-1"]

    # Job detail endpoint returns sanitized description
    job_id = rel_jobs["items"][0]["id"]
    detail = client.get(f"/api/jobs/{job_id}", headers=headers)
    assert detail.status_code == 200
    assert "FastAPI" in detail.json()["description"]

    # Second discovery run: gh-senior disappears -> marked expired (not deleted)
    fake_conns["greenhouse"].batch = [gh_batch[0]]
    r2 = client.post("/api/jobs/discover", headers=headers, json={"sources": ["greenhouse"]})
    assert r2.status_code == 200
    assert r2.json()["total_expired"] == 1
    assert r2.json()["total_updated"] == 1

    # Expired job excluded from default list, still exists in DB with is_active=False
    active_after = client.get(f"/api/jobs?company_id={acme_company_id}", headers=headers).json()
    assert [j["source_job_id"] for j in active_after["items"]] == ["gh-1"]
    expired_row = db_session.scalar(select(Job).where(Job.source_job_id == "gh-senior"))
    assert expired_row is not None and expired_row.is_active is False and expired_row.expired_at is not None


def test_watchlist_user_data_isolation(client: TestClient):
    a = make_user(client, "wl-a@example.com")
    b = make_user(client, "wl-b@example.com")

    created = client.post(
        "/api/companies/watchlist",
        headers=a,
        json={"name": "Private Co", "source": "greenhouse", "board_slug": "privateco", "category": "fintech"},
    )
    assert created.status_code == 201
    wl_id = created.json()["id"]

    # User B cannot see or delete User A's watchlist entry
    assert client.get("/api/companies", headers=b).json() == []
    assert client.delete(f"/api/companies/watchlist/{wl_id}", headers=b).status_code == 404

    # User A can see and delete their own entry
    assert len(client.get("/api/companies", headers=a).json()) == 1
    assert client.delete(f"/api/companies/watchlist/{wl_id}", headers=a).status_code == 204
    assert client.get("/api/companies", headers=a).json() == []


# ------------------------------------------------------------------ Optional LIVE smoke tests (skipped by default)

_LIVE = pytest.mark.skipif(
    os.getenv("RUN_LIVE_CONNECTOR_TESTS") != "1",
    reason="Live connector smoke tests are skipped by default; set RUN_LIVE_CONNECTOR_TESTS=1 to run.",
)


@_LIVE
def test_live_greenhouse_smoke():
    jobs = GreenhouseConnector().fetch_jobs(board_slug="stripe", company_name="Stripe", max_results=5)
    assert isinstance(jobs, list)


@_LIVE
def test_live_lever_smoke():
    jobs = LeverConnector().fetch_jobs(board_slug="netflix", company_name="Netflix", max_results=5)
    assert isinstance(jobs, list)


@_LIVE
def test_live_ashby_smoke():
    jobs = AshbyConnector().fetch_jobs(board_slug="linear", company_name="Linear", max_results=5)
    assert isinstance(jobs, list)


@_LIVE
def test_live_adzuna_smoke():
    conn = AdzunaConnector()
    if conn.get_status().status != "active":
        pytest.skip("ADZUNA_APP_ID / ADZUNA_APP_KEY not set")
    jobs = conn.fetch_jobs(query="software engineer", max_results=5)
    assert isinstance(jobs, list)
