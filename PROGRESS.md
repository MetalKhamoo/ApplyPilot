# ApplyPilot Progress

## Current Phase
Phase 2: Profile and resume upload/extraction. **Complete.** Phase 3 has not been started.

## What Works (verified)
- **Repo layout & Phase 1**: `backend/`, `frontend/`, `docs/`, `docker-compose.yml`, `README.md`, `.gitignore`, `.env.example`, PostgreSQL 16 (`applypilot-postgres` on port `5433`), JWT auth (`register`, `login`, `me`), `GET /api/health`.
- **Alembic**: Migration `19e9fdd05abd` (`profile contact internships achievements`) applied on top of `8891b75ece91`; `alembic current` reports `19e9fdd05abd (head)`.
- **Resume Upload & Validation (`POST /api/profile/resume`)**:
  - Validates `.pdf` and `.docx` extensions, 5 MB default size limit (`413` if oversized), non-empty content, magic bytes (`%PDF-` / `PK\x03\x04`), ZIP structure (`[Content_Types].xml`, `word/document.xml`, 50 MB uncompressed cap), and real parsing via PyMuPDF / `python-docx`.
  - Rejects image-only/empty-text PDFs, encrypted PDFs, corrupt files, and mismatched extensions (`400`/`415`).
  - Stores uploaded files under server-generated UUID filenames in `backend/storage/resumes/<user_id>/` (gitignored), tied to the authenticated user.
  - Supports `?overwrite=true` to replace previously extracted profile sections on re-upload.
  - Rate-limited at 10/minute.
- **Rule-Based Extraction (`backend/app/services/resume_parser.py`)**:
  - Extracts `name`, `email`, `phone`, `links`, `summary`, `education`, `skills`, `projects`, `experience`, `internships`, `certifications`, and `achievements`.
  - Handles PDF-wrapped bullet continuation lines, standalone date-range lines, and unlabeled comma/pipe-separated project tech-stack lines.
  - Strict word-boundary skill matching (`Java` vs `JavaScript`, `React` vs `react`, `Git` vs `GitHub`). Missing fields stay empty; nothing is invented.
  - Resume text is treated strictly as untrusted data.
- **Optional Gemini Refinement (`backend/app/services/gemini_client.py`, `backend/app/services/llm_refine.py`)**:
  - Thin `google-genai` client gated on `GEMINI_API_KEY`. When missing, returns `not_configured` and falls back to rule-based extraction.
  - Passes resume text inside `<resume_text>` delimiters with untrusted-data system instructions, requests strict JSON, and drops any output not grounded in the source resume text.
- **Profile Seeding & Endpoints (`GET /api/profile`, `PUT /api/profile`)**:
  - Seeds candidate profile from `RULES.md` on first access (BTech CS AI & DS, STME NMIMS Navi Mumbai, 2027, target titles, locations, experience level, and 14 seed skills starting as `verified: false`).
  - Resume upload marks skills as `verified: true` only when found in the uploaded resume; fills empty fields by default without overwriting user edits (unless `overwrite=true`).
  - `PUT /api/profile` persists all editable fields and prevents clients from self-verifying skills.
- **Automated tests**: 47/47 passing against real PostgreSQL (`test_auth.py`, `test_profile.py`, `test_schema.py`), using generated test-fixture PDF and DOCX files (`backend/tests/fixtures/make_fixtures.py`) and a dev/test-only mock for Gemini refinement.
- **Frontend (`frontend/src/ProfilePage.tsx`, `frontend/src/App.tsx`, `frontend/src/lib/api.ts`)**:
  - Dark theme Profile page with Home/Profile navigation, resume upload card (with Overwrite checkbox and Gemini status badge), loading skeletons, error/success banners, and editable sections for personal details, skills (with Verified/Unverified badges), target titles, preferred locations, experience level, education, projects, work experience, internships, certifications, and achievements.
  - `npm run build` (`tsc -b && vite build`) passes cleanly.
- **Manual check in a real browser**: User verified the live Profile page and uploaded a real PDF resume (`PrathamDeepak_Resume_SWD.pdf`), reported wrapped-bullet and unlabeled tech-stack project parsing bugs, and confirmed the fix after re-uploading.

## Test Output (backend, run 2026-12-08)
```
============================= test session starts =============================
platform win32 -- Python 3.13.3, pytest-8.3.5, pluggy-1.7.0 -- D:\Pratham\Projects\ApplyPilot\backend\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\Pratham\Projects\ApplyPilot\backend
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0
collecting ... collected 47 items

tests/test_auth.py::test_health_endpoint PASSED                          [  2%]
tests/test_auth.py::test_all_required_tables_exist PASSED                [  4%]
tests/test_auth.py::test_register_success_hashes_password_and_issues_jwt PASSED [  6%]
tests/test_auth.py::test_register_duplicate_email_returns_409 PASSED     [  8%]
tests/test_auth.py::test_register_weak_password_returns_422 PASSED       [ 10%]
tests/test_auth.py::test_login_success_and_protected_me_endpoint PASSED  [ 12%]
tests/test_auth.py::test_login_invalid_credentials_returns_401 PASSED    [ 14%]
tests/test_auth.py::test_protected_endpoint_requires_valid_jwt PASSED    [ 17%]
tests/test_profile.py::test_extraction_from_pdf_fixture PASSED           [ 19%]
tests/test_profile.py::test_extraction_from_docx_fixture PASSED          [ 21%]
tests/test_profile.py::test_nothing_is_invented_when_sections_are_missing PASSED [ 23%]
tests/test_profile.py::test_skill_matching_has_strict_boundaries PASSED  [ 25%]
tests/test_profile.py::test_upload_rejects_wrong_or_fake_files[txt] PASSED [ 27%]
tests/test_profile.py::test_upload_rejects_wrong_or_fake_files[exe] PASSED [ 29%]
tests/test_profile.py::test_upload_rejects_wrong_or_fake_files[no-extension] PASSED [ 31%]
tests/test_profile.py::test_upload_rejects_wrong_or_fake_files[text-as-pdf] PASSED [ 34%]
tests/test_profile.py::test_upload_rejects_wrong_or_fake_files[text-as-docx] PASSED [ 36%]
tests/test_profile.py::test_upload_rejects_wrong_or_fake_files[pdf-as-docx] PASSED [ 38%]
tests/test_profile.py::test_upload_rejects_wrong_or_fake_files[docx-as-pdf] PASSED [ 40%]
tests/test_profile.py::test_upload_rejects_wrong_or_fake_files[empty] PASSED [ 42%]
tests/test_profile.py::test_upload_rejects_wrong_or_fake_files[corrupt-pdf] PASSED [ 44%]
tests/test_profile.py::test_upload_rejects_zip_that_is_not_docx PASSED   [ 46%]
tests/test_profile.py::test_upload_rejects_oversized_file PASSED         [ 48%]
tests/test_profile.py::test_upload_rejects_pdf_without_text PASSED       [ 51%]
tests/test_profile.py::test_upload_requires_authentication PASSED        [ 53%]
tests/test_profile.py::test_profile_endpoints_require_auth PASSED        [ 55%]
tests/test_profile.py::test_get_profile_seeds_from_rules_with_unverified_skills PASSED [ 57%]
tests/test_profile.py::test_upload_verifies_only_skills_found_in_resume PASSED [ 59%]
tests/test_profile.py::test_docx_upload_works_end_to_end PASSED          [ 61%]
tests/test_profile.py::test_stored_filename_is_server_generated_inside_user_directory PASSED [ 63%]
tests/test_profile.py::test_put_profile_persists_all_edits PASSED        [ 65%]
tests/test_profile.py::test_put_cannot_self_verify_skills PASSED         [ 68%]
tests/test_profile.py::test_put_keeps_verified_status_for_kept_skills PASSED [ 70%]
tests/test_profile.py::test_put_validation_errors_return_422[payload0] PASSED [ 72%]
tests/test_profile.py::test_put_validation_errors_return_422[payload1] PASSED [ 74%]
tests/test_profile.py::test_put_validation_errors_return_422[payload2] PASSED [ 76%]
tests/test_profile.py::test_put_validation_errors_return_422[payload3] PASSED [ 78%]
tests/test_profile.py::test_put_validation_errors_return_422[payload4] PASSED [ 80%]
tests/test_profile.py::test_put_validation_errors_return_422[payload5] PASSED [ 82%]
tests/test_profile.py::test_users_cannot_see_or_modify_each_others_data PASSED [ 85%]
tests/test_profile.py::test_resume_text_is_inert_data PASSED             [ 87%]
tests/test_profile.py::test_llm_output_is_grounded_and_resume_is_passed_only_as_delimited_data PASSED [ 89%]
tests/test_profile.py::test_llm_failure_and_missing_key_fall_back_to_rules PASSED [ 91%]
tests/test_profile.py::test_upload_rate_limit_is_enforced PASSED         [ 93%]
tests/test_profile.py::test_projects_handle_wrapped_bullets_dates_and_unlabeled_tech_stack PASSED [ 95%]
tests/test_profile.py::test_resume_upload_overwrite_replaces_existing_projects PASSED [ 97%]
tests/test_schema.py::test_jobs_unique_constraint_on_source_and_source_job_id PASSED [100%]

============================= 47 passed in 5.10s ==============================
```

## What Needs Credentials
- `GEMINI_API_KEY`: **set and verified** (`backend/scripts/check_gemini.py` returned `OK` using `gemini-3.5-flash-lite`).
- Adzuna keys, Gmail OAuth: not needed until Phases 3 and 8.

## Not Verified / Incomplete
- **Live Gemini resume refinement end-to-end**: `GEMINI_API_KEY` connectivity is verified (`OK` via `backend/scripts/check_gemini.py`), though live Gemini resume refinement through `POST /api/profile/resume` has only been tested with a dev/test mock in `test_profile.py`.
- **Automated browser-agent UI verification**: blocked because Chrome remote debugging is not enabled (`ENOENT: ...\Google\Chrome\User Data\DevToolsActivePort`). Edit/save and error states are verified by backend automated tests (`test_profile.py`) and TypeScript/Vite build, not yet by an automated browser run.
- **No frontend automated tests.**
- **`.env` uses a development JWT secret**; replace it before any real deployment.
- **No refresh tokens or logout invalidation**; JWT expires after 60 minutes.
- **Backend and frontend are not in Docker Compose**; only PostgreSQL is.
- Phases 3-9 not started: discovery connectors, matching, tailoring, approval queue, Playwright submission, scheduler/Gmail/analytics, polish.

## Known Bugs / Notes
- **Rule-based parser limitations**: Works well for standard single-column resumes (including wrapped bullets and unlabeled comma-separated project tech lines), but unusual multi-column PDF layouts or scanned/image-only PDFs may still require manual edits in the Profile UI (or optional Gemini refinement).
- **Starting Vite**: use `npm run dev` from `frontend/`, or `.\node_modules\.bin\vite.cmd --host 127.0.0.1 --port 5173`.
- Docker Desktop must be open before `docker compose up -d postgres`.
- The pytest suite shares the dev database using rolled-back transactions and filters queries by test user ID so real user rows are unaffected.
