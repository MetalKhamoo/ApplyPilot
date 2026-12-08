# ApplyPilot Progress

## Current Phase
Phase 2: Profile and resume upload/extraction. **Complete.** Phase 3 has not been started.

## What Works (verified)
- **Repo layout & Phase 1**: `backend/`, `frontend/`, `docs/`, `docker-compose.yml`, `README.md`, `.gitignore`, `.env.example`, PostgreSQL 16 (`applypilot-postgres` on port `5433`), JWT auth (`register`, `login`, `me`), `GET /api/health`.
- **Alembic**: Migration `19e9fdd05abd` (`profile contact internships achievements`) applied on top of `8891b75ece91`; `alembic current` reports `19e9fdd05abd (head)`.
- **Resume Upload & Validation (`POST /api/profile/resume`)**:
  - Validates `.pdf` and `.docx` extensions, 5 MB default size limit (`413` if oversized), non-empty content, magic bytes (`%PDF-` / `PK\x03\x04`), ZIP structure (`[Content_Types].xml`, `word/document.xml`, 50 MB uncompressed cap), and real parsing via PyMuPDF / `python-docx`.
  - Rejects image-only/empty-text PDFs, corrupt files, and mismatched extensions (`400`/`415`).
  - Stores uploaded files under server-generated UUID filenames in `backend/storage/resumes/<user_id>/` (gitignored), tied to the authenticated user.
  - Rate-limited at 10/minute.
- **Rule-Based Extraction (`backend/app/services/resume_parser.py`)**:
  - Extracts `name`, `email`, `phone`, `links`, `summary`, `education`, `skills`, `projects`, `experience`, `internships`, `certifications`, and `achievements`.
  - Strict word-boundary skill matching (`Java` vs `JavaScript`, `React` vs `react`, `Git` vs `GitHub`). Missing fields stay empty; nothing is invented.
  - Resume text is treated strictly as untrusted data.
- **Optional Gemini Refinement (`backend/app/services/gemini_client.py`, `backend/app/services/llm_refine.py`)**:
  - Thin `google-genai` client gated on `GEMINI_API_KEY`. When missing, returns `not_configured` and falls back to rule-based extraction.
  - Passes resume text inside `<resume_text>` delimiters with untrusted-data system instructions, requests strict JSON, and drops any output not grounded in the source resume text.
- **Profile Seeding & Endpoints (`GET /api/profile`, `PUT /api/profile`)**:
  - Seeds candidate profile from `RULES.md` on first access (BTech CS AI & DS, STME NMIMS Navi Mumbai, 2027, target titles, locations, experience level, and 14 seed skills starting as `verified: false`).
  - Resume upload marks skills as `verified: true` only when found in the uploaded resume; fills empty fields without overwriting user edits.
  - `PUT /api/profile` persists all editable fields and prevents clients from self-verifying skills.
- **Automated tests**: 45/45 passing against real PostgreSQL (`test_auth.py`, `test_profile.py`, `test_schema.py`), using generated test-fixture PDF and DOCX files (`backend/tests/fixtures/make_fixtures.py`) and a dev/test-only mock for Gemini refinement.
- **Frontend (`frontend/src/ProfilePage.tsx`, `frontend/src/App.tsx`)**:
  - Dark theme Profile page with Home/Profile navigation, resume upload card, Gemini status indicator, loading skeletons, error/success banners, and editable sections for personal details, skills (with Verified/Unverified badges), target titles, preferred locations, experience level, education, projects, work experience, internships, certifications, and achievements.
  - `npm run build` (`tsc -b && vite build`) passes cleanly.
- **Live API smoke check**: Started `uvicorn app.main:app` on port `8011`; `GET /api/health` returned `200 OK` (`gemini_configured: false`) and `GET /api/profile` without auth returned `401 Unauthorized`.

## Test Output (backend, run 2026-12-08)
```
============================= test session starts =============================
platform win32 -- Python 3.13.3, pytest-8.3.5, pluggy-1.7.0 -- D:\Pratham\Projects\ApplyPilot\backend\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\Pratham\Projects\ApplyPilot\backend
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0
collecting ... collected 45 items

...
45 passed in 4.83s
```

## What Needs Credentials
- `GEMINI_API_KEY`: not set. `/api/health` and `/api/profile` report `gemini_configured: false` / `"Not configured (rule-based extraction only)"`. To enable optional Gemini resume refinement: set `GEMINI_API_KEY` in `.env`.
- Adzuna keys, Gmail OAuth: not needed until Phases 3 and 8.

## Not Verified / Incomplete
- **Live Gemini refinement** is not verified because `GEMINI_API_KEY` is not set (only tested with a dev/test mock in `test_profile.py`).
- **Interactive UI in a real browser**: `npm run build` passed, and the backend API was smoke-tested live, but the Phase 2 Profile UI has not yet been manually clicked through in a real browser.
- **No frontend automated tests.**
- **`.env` uses a development JWT secret**; replace it before any real deployment.
- Phases 3-9 not started: discovery connectors, matching, tailoring, approval queue, Playwright submission, scheduler/Gmail/analytics, polish.

## Known Bugs / Notes
- **Starting Vite**: use `npm run dev` from `frontend/`, or `.\node_modules\.bin\vite.cmd --host 127.0.0.1 --port 5173`.
- Docker Desktop must be open before `docker compose up -d postgres`.
- The pytest suite shares the dev database using rolled-back transactions.
