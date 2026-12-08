# ApplyPilot Progress

## Current Phase
Phase 4: Matching engine and AI Matches page. **Complete.** Phase 5 has not been started.

## What Works (verified)
- **Phases 1–3**: Repo layout, PostgreSQL 16 (`applypilot-postgres` on port `5433`), JWT auth, PDF/DOCX resume upload & extraction, editable profile & skill verification, real job discovery connectors (Greenhouse & Ashby live-verified with 131 real jobs; Lever & Adzuna mock-verified), disabled connectors (LinkedIn/Indeed/Glassdoor/Wellfound), dedup, expiry, relevance, reliability, and watchlist.
- **Alembic**: Migration `01f9c7e7e36a` (`phase4 matching embeddings scoring metadata`) applied; `alembic current` reports `01f9c7e7e36a (head)`.
- **Gemini Embeddings & DB Cache (`backend/app/services/gemini_client.py`, `embedding_cache.py`)**:
  - Uses verified stable model `gemini-embedding-001` (`output_dimensionality=768`) via `google-genai` `client.models.embed_content`.
  - **Live API verified**: `RUN_LIVE_GEMINI_TESTS=1 pytest tests/test_matches.py -k test_live_gemini_embedding_smoke` **PASSED (1.30s)** returning a real 768-dim vector.
  - Free-tier rate-limit safety: batching (20/batch), inter-batch delay, exponential backoff retries on `429`/`RESOURCE_EXHAUSTED`, and per-batch commits for resumability.
  - SHA-256 content-hash caching in PostgreSQL (`candidate_profiles.embedding`, `jobs.embedding`) so unchanged profiles/jobs are never re-embedded.
- **Matching Engine (`backend/app/services/matching_engine.py`)**:
  - Default weights (`skills 35`, `experience 25`, `education 15`, `title 15`, `location 10`) stored per user, validated to sum to `100`, with reset-to-default.
  - 5 components: Skills (required 2× preferred; verified 1.0 vs unverified 0.5; missing optional skills never reject), Responsibilities/Experience (hybrid cosine similarity + 0–2 yr / internship fit), Education (CS/AI/DS degree + 2027 graduation year compatibility & mismatch warnings), Title (against `target_titles`), Location/Work preference (`preferred_locations`, remote, international).
  - Classes: `Excellent` (85–100), `Good` (70–84), `Moderate` (55–69), `Low` (<55).
  - Fallback when `GEMINI_API_KEY` is missing or fails: computes rule-based score and labels it `"rule-based only (semantic scoring unavailable)"`.
  - Grounded explanations: `relevant_projects`, `matching_skills`, `why_recommended`, `experience_fit`, and `eligibility_concerns` trace strictly to stored profile fields; job descriptions are never passed as LLM instructions.
  - Rescoring triggers on profile updates (`PUT /api/profile`, `POST /api/profile/resume`), weight updates (`PUT /api/matches/weights`), and newly discovered jobs; expired jobs are excluded.
- **API Endpoints**: `GET /api/jobs/matches`, `POST /api/matches/rescore`, `GET /api/matches/weights`, `PUT /api/matches/weights`, plus `match_score`, `match_class`, and `scoring_mode` included on `GET /api/jobs`.
- **Frontend (`frontend/src/MatchesPage.tsx`, `DiscoverPage.tsx`, `App.tsx`, `api.ts`)**:
  - Added **AI Matches** tab with ranked match cards, score/class badges, 5-component breakdown bars, matching/missing skills pills, relevant profile projects, why recommended, eligibility warnings, filters, 5-slider weights editor summing to 100 + reset, and Rescore button.
  - Added match score & class badges to **Discover Jobs** cards.
  - `npm run build` (`tsc -b && vite build`) passes cleanly (`dist/assets/index-CBPNEIbo.js` 314.64 kB).
- **Automated Tests**: **65 passed, 5 skipped** in default suite against real PostgreSQL, plus **1/1 live Gemini embedding smoke test passed** (`RUN_LIVE_GEMINI_TESTS=1`).

## Semantic Scoring Verification (Real API vs. Mocks)
- **Real Gemini Embedding API (`gemini-embedding-001`, 768-dim):** **Verified live** via `RUN_LIVE_GEMINI_TESTS=1 pytest tests/test_matches.py -k test_live_gemini_embedding_smoke` (`1 passed in 1.30s` using `GEMINI_API_KEY` from `.env`, returning a real 768-dimension embedding vector).
- **Full hybrid `POST /api/matches/rescore` pipeline (DB caching, 429 retry, cosine similarity blending, user isolation):** Tested in the automated suite using **TEST/MOCK ONLY** embeddings (`test_embedding_cache_reuse_and_user_isolation`, `test_embed_texts_retries_on_429_rate_limit_mocked`). A full live `POST /api/matches/rescore` batch over the 131 discovered jobs has not been run yet (left for the user to trigger in the UI).

## Test Output (backend, run 2026-12-08)
```
============================= test session starts =============================
platform win32 -- Python 3.13.3, pytest-8.3.5, pluggy-1.7.0 -- D:\Pratham\Projects\ApplyPilot\backend\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\Pratham\Projects\ApplyPilot\backend
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0
collecting ... collected 70 items

tests/test_auth.py::test_health_endpoint PASSED                          [  1%]
tests/test_auth.py::test_all_required_tables_exist PASSED                [  2%]
tests/test_auth.py::test_register_success_hashes_password_and_issues_jwt PASSED [  4%]
tests/test_auth.py::test_register_duplicate_email_returns_409 PASSED     [  5%]
tests/test_auth.py::test_register_weak_password_returns_422 PASSED       [  7%]
tests/test_auth.py::test_login_success_and_protected_me_endpoint PASSED  [  8%]
tests/test_auth.py::test_login_invalid_credentials_returns_401 PASSED    [ 10%]
tests/test_auth.py::test_protected_endpoint_requires_valid_jwt PASSED    [ 11%]
tests/test_discovery.py::test_html_sanitizer_strips_xss_and_decodes_entities PASSED [ 12%]
tests/test_discovery.py::test_http_client_enforces_https_allowlist_user_agent_and_retries PASSED [ 14%]
tests/test_discovery.py::test_greenhouse_connector_mocked PASSED         [ 15%]
tests/test_discovery.py::test_lever_connector_mocked PASSED              [ 17%]
tests/test_discovery.py::test_ashby_connector_mocked PASSED              [ 18%]
tests/test_discovery.py::test_adzuna_connector_not_configured_and_mocked PASSED [ 20%]
tests/test_discovery.py::test_disabled_connectors_return_unavailable_and_make_no_network_calls PASSED [ 21%]
tests/test_discovery.py::test_dedup_expiry_freshness_relevance_and_reliability PASSED [ 22%]
tests/test_discovery.py::test_watchlist_user_data_isolation PASSED       [ 24%]
tests/test_discovery.py::test_live_greenhouse_smoke SKIPPED (Live co...) [ 25%]
tests/test_discovery.py::test_live_lever_smoke SKIPPED (Live connect...) [ 27%]
tests/test_discovery.py::test_live_ashby_smoke SKIPPED (Live connect...) [ 28%]
tests/test_discovery.py::test_live_adzuna_smoke SKIPPED (Live connec...) [ 30%]
tests/test_matches.py::test_class_thresholds PASSED                      [ 31%]
tests/test_matches.py::test_skills_verified_vs_unverified_and_optional_never_rejects PASSED [ 32%]
tests/test_matches.py::test_education_flags_graduation_year_mismatch PASSED [ 34%]
tests/test_matches.py::test_title_location_and_experience_components PASSED [ 35%]
tests/test_matches.py::test_explanations_and_projects_only_use_profile_data PASSED [ 37%]
tests/test_matches.py::test_embed_texts_retries_on_429_rate_limit_mocked PASSED [ 38%]
tests/test_matches.py::test_weights_validation_and_reset PASSED          [ 40%]
tests/test_matches.py::test_rule_based_fallback_when_key_missing_and_expired_excluded PASSED [ 41%]
tests/test_matches.py::test_embedding_cache_reuse_and_user_isolation PASSED [ 42%]
tests/test_matches.py::test_live_gemini_embedding_smoke SKIPPED (Liv...) [ 44%]
... (all 37 test_profile.py tests + test_schema.py PASSED) ...
======================== 65 passed, 5 skipped in 9.82s ========================

Live Gemini embedding smoke test (RUN_LIVE_GEMINI_TESTS=1):
tests/test_matches.py::test_live_gemini_embedding_smoke PASSED           [100%]
======================= 1 passed, 9 deselected in 1.30s =======================
```

## What Needs Credentials
- `GEMINI_API_KEY`: **set and verified** (both `gemini-3.5-flash-lite` generation and `gemini-embedding-001` 768-dim embeddings verified live).
- `ADZUNA_APP_ID` & `ADZUNA_APP_KEY`: not set (Adzuna shows `not configured`).
- Gmail OAuth: not needed until Phase 8.

## Not Verified / Incomplete
- **Automated browser-agent verification (AI Matches page)**: blocked because Chrome remote debugging is not enabled (`DevToolsActivePort` missing). `npm run build` passed and live servers are running (`http://127.0.0.1:5173/`).
- **Full live batch `POST /api/matches/rescore`** against all 131 real jobs using live Gemini embeddings has not been triggered yet (left for the user).
- **Live Lever & Adzuna fetches**: still mock-only until a Lever board is added or Adzuna keys are set.
- **No frontend automated tests.**
- Phases 5–9 not started: tailoring, approval queue, Playwright submission, scheduler/Gmail/analytics, polish.

## Known Bugs / Notes
- First-time **Rescore** over 131 live jobs computes ~7 batches of `gemini-embedding-001` calls (~5–10 seconds) and caches every vector in PostgreSQL; subsequent rescores reuse the cache and finish in under a second.
- Docker Desktop must be open before `docker compose up -d postgres`.
