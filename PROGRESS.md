# ApplyPilot Progress

## Current Phase
Phase 1: Scaffold + models + migration + auth + minimal login UI (Completed)

## What Works
- Repository layout created: `backend/`, `frontend/`, `docs/`, `docker-compose.yml`, `README.md`, `.gitignore`, `.env.example`.
- PostgreSQL 16 Docker Compose service (`applypilot-postgres`, mapped to host port `5433` to avoid colliding with local PostgreSQL 18 on `5432`).
- FastAPI application (`backend/app/main.py`) configured from `.env` via `pydantic-settings` (`backend/app/core/config.py`).
- All 18 SQLAlchemy 2.0 models implemented with UUID primary keys, foreign keys, timezone-aware timestamps, indexes, and unique constraint `uq_jobs_source_source_job_id` on `jobs(source, source_job_id)`:
  `users`, `candidate_profiles`, `skills`, `resumes`, `resume_versions`, `companies`, `company_watchlists`, `jobs`, `job_skills`, `job_matches`, `applications`, `application_documents`, `application_answers`, `application_events`, `notifications`, `automation_settings`, `automation_logs`, `source_integrations`.
- Alembic configured and initial migration (`8891b75ece91_initial_schema.py`) applied cleanly to PostgreSQL (`alembic upgrade head`).
- Auth endpoints implemented with Argon2 password hashing (`pwdlib[argon2]`), JWT tokens (`PyJWT`), Pydantic validation, and rate limiting (`slowapi`):
  - `POST /api/auth/register`
  - `POST /api/auth/login`
  - `GET /api/auth/me` (protected endpoint)
  - `GET /api/health`
- Automated `pytest` suite (`9/9` passing against real PostgreSQL): registration, duplicate email `409`, weak password `422`, login + `/api/auth/me`, invalid credentials `401`, missing/invalid JWT `401`, health check, all 18 tables present, and `jobs` unique constraint enforcement.
- Minimal React + TypeScript + Vite + Tailwind CSS dark-theme Login/Register UI (`frontend/src/App.tsx`) built cleanly (`tsc -b && vite build`) and verified live through the Vite `/api` proxy against FastAPI + PostgreSQL.

## What Needs Credentials
- `GEMINI_API_KEY`: Not configured in `.env` (`GET /api/health` reports `gemini_configured: false`, and the UI displays `Not configured`). Needed in later phases for LLM tailoring and embeddings.
- Job source / Gmail OAuth credentials: Not applicable until Phases 3 and 8.

## Incomplete / Remaining Phases
- Phase 2: Profile and resume upload/extraction
- Phase 3: Discovery connectors, dedup, expiry, watchlist
- Phase 4: Matching engine and AI Matches page
- Phase 5: Tailored resume, cover letter, answers, versions, diffs
- Phase 6: Approval queue and tracker
- Phase 7: Playwright submission (Greenhouse, Lever), dry-run default
- Phase 8: APScheduler, notifications, optional Gmail, analytics
- Phase 9: Polish, README, .env.example, final honest status report

## Known Bugs / Notes
- `docker-compose.yml` defaults `POSTGRES_PORT` to `5433` because a local PostgreSQL 18 instance is running on `5432` on this machine.
- When running outside this agent session, ensure Docker Desktop is open on Windows before running `docker compose up -d postgres`, `uvicorn`, or `npm run dev`.
