# Phase 4: Matching Engine & AI Matches Page

## Implemented Scope
- **Migration (`01f9c7e7e36a`)**:
  - `candidate_profiles` & `jobs`: added `embedding` (JSONB), `embedding_hash`, `embedding_model`.
  - `job_matches`: added `scoring_mode`, `scoring_note`, `profile_hash`, `job_hash`, `scored_at`.
- **Gemini Embeddings Client & DB Cache (`backend/app/services/gemini_client.py`, `embedding_cache.py`)**:
  - Uses verified stable model `gemini-embedding-001` (`output_dimensionality=768`) via `google-genai` `client.models.embed_content`.
  - Free-tier safety: batching (default 20), inter-batch delay, exponential backoff retries on `429` / `RESOURCE_EXHAUSTED`, and per-batch commits for resumability.
  - SHA-256 content-hash caching in PostgreSQL so unchanged profiles/jobs are never re-embedded.
- **Matching Engine (`backend/app/services/matching_engine.py`)**:
  - Default weights: `skills 35`, `experience 25`, `education 15`, `title 15`, `location 10` (per-user in DB, validated to total 100, with reset-to-default).
  - 5 components (0–100): Skills (required 2× preferred; verified 1.0 vs unverified 0.5; missing optional skills never reject), Responsibilities/Experience (hybrid semantic cosine similarity + 0–2 yr level check), Education (CS/AI/DS degree + 2027 graduation year compatibility & mismatch warnings), Title (against `target_titles`), Location/Work preference (`preferred_locations`, remote, international).
  - Classes: `Excellent` (85–100), `Good` (70–84), `Moderate` (55–69), `Low` (<55).
  - Fallback when `GEMINI_API_KEY` is missing or fails: computes rule-based score and labels it `"rule-based only (semantic scoring unavailable)"`.
  - Grounded explanations: `relevant_projects`, `matching_skills`, `why_recommended`, `experience_fit`, and `eligibility_concerns` trace strictly to stored profile fields; job text is never passed as LLM instructions.
  - Rescoring triggers on profile updates, weight updates, and newly discovered jobs; expired jobs are excluded.
- **Endpoints**: `GET /api/jobs/matches`, `POST /api/matches/rescore`, `GET /api/matches/weights`, `PUT /api/matches/weights`, plus match score fields on `GET /api/jobs`.
- **Frontend**: `MatchesPage.tsx` (ranked cards, class colors, 5-component bars, skills pills, relevant profile projects, eligibility warnings, filters, 5-slider weights editor summing to 100 + reset, Rescore button) and match badges on `DiscoverPage.tsx`.
