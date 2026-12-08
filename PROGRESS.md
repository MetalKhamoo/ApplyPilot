# ApplyPilot Progress

## Current Phase
Phase 1: Scaffold + models + migration + auth + minimal login UI. **Complete.** Phase 2 has not been started.

## What Works (verified)
- **Repo layout**: `backend/`, `frontend/`, `docs/`, `docker-compose.yml`, `README.md`, `.gitignore` (includes `.env`), `.env.example`.
- **PostgreSQL 16** via Docker Compose (`applypilot-postgres`), host port `5433` (local PostgreSQL 18 already uses `5432`).
- **FastAPI app** configured from environment variables (`backend/app/core/config.py`).
- **18 SQLAlchemy models** (UUID keys, FKs, timestamps, indexes). `jobs` has unique constraint `uq_jobs_source_source_job_id` on `(source, source_job_id)`.
- **Alembic**: initial migration `8891b75ece91` applied; `alembic current` reports `8891b75ece91 (head)`.
- **Auth API**: `POST /api/auth/register`, `POST /api/auth/login`, protected `GET /api/auth/me`, plus `GET /api/health`. Argon2 password hashing, JWT, Pydantic validation, rate limiting (30/min on register/login).
- **Automated tests**: 9/9 passing against real PostgreSQL (output below).
- **Frontend**: React + TypeScript + Vite + Tailwind dark login/register page; `npm run build` passes.
- **Manual check by the user in a real browser** (screenshot): login succeeded, the "Authenticated Session" card showed name, email and user ID (so `/api/auth/me` returned the account), and "Gemini API: Not configured" was displayed.

## Test Output (backend, run 2026-12-08)
```
============================= test session starts =============================
platform win32 -- Python 3.13.3, pytest-8.3.5, pluggy-1.7.0
rootdir: D:\Pratham\Projects\ApplyPilot\backend
configfile: pytest.ini
collected 9 items

tests/test_auth.py::test_health_endpoint PASSED                          [ 11%]
tests/test_auth.py::test_all_required_tables_exist PASSED                [ 22%]
tests/test_auth.py::test_register_success_hashes_password_and_issues_jwt PASSED [ 33%]
tests/test_auth.py::test_register_duplicate_email_returns_409 PASSED     [ 44%]
tests/test_auth.py::test_register_weak_password_returns_422 PASSED       [ 55%]
tests/test_auth.py::test_login_success_and_protected_me_endpoint PASSED  [ 66%]
tests/test_auth.py::test_login_invalid_credentials_returns_401 PASSED    [ 77%]
tests/test_auth.py::test_protected_endpoint_requires_valid_jwt PASSED    [ 88%]
tests/test_schema.py::test_jobs_unique_constraint_on_source_and_source_job_id PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\starlette\testclient.py:37
  DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
======================== 9 passed, 1 warning in 1.43s =========================
```

## What Needs Credentials
- `GEMINI_API_KEY`: not set. `/api/health` reports `gemini_configured: false` and the UI shows "Not configured". Needed from the later LLM/embedding phases. To enable: put the key in `.env`.
- Adzuna keys, Gmail OAuth: not needed until Phases 3 and 8.

## Not Verified / Incomplete
- **Wrong-password and duplicate-email errors were verified only by automated tests** (`401` and `409`), not yet seen in the real UI. The browser-agent run could not start (Chrome remote debugging not enabled), so no automated UI test was done.
- **Rate limiting** is configured but has no test.
- **No frontend automated tests.**
- **`.env` uses a development JWT secret**; replace it before any real deployment.
- **No refresh tokens or logout invalidation**; the token just expires (60 minutes).
- **Backend and frontend are not in Docker Compose**; only PostgreSQL is.
- Phases 2-9 not started: profile/resume, discovery connectors, matching, tailoring, approval queue, Playwright submission, scheduler/Gmail/analytics, polish.

## Known Bugs / Notes
- **Cosmetic**: the authenticated card subtitle shows literal backticks around `/api/auth/me`.
- **Starting Vite**: in PowerShell, `npm run dev -- --host ... --port ...` dropped the flags and served nothing. Use `npm run dev` from `frontend/`, or run `.\node_modules\.bin\vite.cmd --host 127.0.0.1 --port 5173`, and open `http://127.0.0.1:5173`.
- Docker Desktop must be open before `docker compose up -d postgres`.
- Test warning from Starlette's test client (`anyio` deprecation); harmless.
- The pytest suite shares the dev database, using rolled-back transactions. Your registered account is kept.
- Git remote: `origin` is `https://github.com/MetalKhamoo/ApplyPilot.git`. Pushing here needed `git -c http.sslBackend=openssl` because the default Windows TLS backend rejected the certificate chain. The latest PROGRESS.md changes are not yet committed or pushed.
