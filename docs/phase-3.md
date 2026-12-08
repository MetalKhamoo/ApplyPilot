# Phase 3: Discovery Connectors, Dedup, Expiry & Watchlist

## Implemented Scope
- **Migration (`07c8a8cc9320`)**:
  - `company_watchlists`: added `category` and `careers_url`.
  - `jobs`: added `is_duplicate` and `duplicate_of_job_id` (nullable self-FK).
  - `source_integrations`: added `success_runs` and `last_error`.
- **Network Safety & Sanitization**:
  - `backend/app/services/http_client.py`: HTTPS-only, strict per-connector host allowlist, explicit `User-Agent`, timeouts, inter-request rate limiting, and exponential-backoff retries on `429`/`5xx`.
  - `backend/app/services/html_sanitizer.py`: Strips `<script>`, `<style>`, `<iframe>`, event handlers, and HTML tags (including double-encoded entities) into safe plain text before storage and display.
- **Connectors (`backend/app/services/connectors/`)**:
  - `base.py`: `BaseConnector`, `ConnectorStatus` (`active | not_configured | unavailable`), `NormalizedJob`.
  - Real connectors verified against official APIs: `greenhouse.py`, `lever.py`, `ashby.py`, `adzuna.py` (India country code `in` by default, configurable via `ADZUNA_COUNTRY`).
  - Disabled connectors (`disabled.py`): `linkedin`, `indeed`, `glassdoor`, `wellfound` returning `"unavailable: no public API / terms prohibit automation"` with zero network calls.
- **Discovery Pipeline (`backend/app/services/discovery_service.py`)**:
  - Rule-based required/preferred skill extraction and explicit-only experience extraction.
  - Same-source dedup on `(source, source_job_id)` plus cross-source dedup via `dedup_hash` (`company + title + location`).
  - Expiry detection: missing jobs from a re-fetched board are marked `is_active=False`, `expired_at=now` (never deleted).
  - Freshness filter (`freshness_days`), profile relevance filter (`relevant_only`), source reliability tracking, and search history.
- **Endpoints**: `GET /api/jobs`, `GET /api/jobs/{id}`, `POST /api/jobs/discover`, `GET /api/companies`, `POST /api/companies/watchlist`, `DELETE /api/companies/watchlist/{id}`.
- **Frontend**: `DiscoverPage.tsx` (source statuses, discovery trigger, filters, relevance toggle, job list + sanitized detail modal) and `CompaniesPage.tsx` (watchlist CRUD, categories, career URL, new-since-last-check indicator, latest openings).
