# Phase 2: Profile and Resume Upload / Extraction

## Implemented Scope
- **Migration (`19e9fdd05abd`)**: Added `full_name`, `email`, `phone`, `internships` (JSONB), and `achievements` (JSONB) to `candidate_profiles`.
- **Upload Validation & Storage (`backend/app/services/resume_validation.py`)**:
  - Accepts only `.pdf` and `.docx` extensions, up to `MAX_RESUME_BYTES` (default 5 MB).
  - Validates magic bytes (`%PDF-` for PDF, `PK\x03\x04` for DOCX), ZIP structure (`[Content_Types].xml` and `word/document.xml`, with a 50 MB uncompressed zip-bomb cap), and actual parsing via PyMuPDF / `python-docx`.
  - Rejects empty files, scanned/image-only PDFs with no readable text, encrypted PDFs, corrupt files, and mismatched extensions.
  - Stores accepted files under a server-generated UUID filename inside `storage/resumes/<user_id>/` (never using the client filename as a path).
- **Rule-Based Extraction (`backend/app/services/resume_parser.py`)**:
  - Deterministic extraction of `name`, `email`, `phone`, `links`, `summary`, `education`, `skills`, `projects`, `experience`, `internships`, `certifications`, and `achievements`.
  - Strict word-boundary skill matching so `Java` does not match `JavaScript`, `React` does not match the verb `react`, and `Git` does not match `GitHub`.
  - Missing fields remain empty (`""` or `[]`); nothing is invented.
- **Optional Gemini Refinement (`backend/app/services/gemini_client.py`, `backend/app/services/llm_refine.py`)**:
  - Thin `google-genai` client gated on `GEMINI_API_KEY`. When missing, returns `not_configured` and falls back to rule-based extraction.
  - Wraps resume text in `<resume_text>` delimiters with explicit untrusted-data system instructions, requests strict JSON, and filters out any output not grounded in the source resume text.
- **Profile Seeding & Endpoints (`backend/app/api/routes/profile.py`, `backend/app/services/profile_service.py`)**:
  - `GET /api/profile`: Seeds the candidate profile from `RULES.md` on first access (with all 14 seed skills starting as `verified: false`).
  - `PUT /api/profile`: Full Pydantic-validated profile update. Clients cannot self-verify skills.
  - `POST /api/profile/resume`: Rate-limited (10/min) multipart upload that extracts fields, fills empty profile fields without overwriting user edits, and marks skills as `verified: true` only when found in the uploaded resume.
- **Frontend (`frontend/src/ProfilePage.tsx`, `frontend/src/App.tsx`, `frontend/src/lib/api.ts`)**:
  - Added Home / Profile navigation in the header.
  - Editable sections for personal details, skills (with Verified / Unverified badges), target titles, preferred locations, experience level, education, projects, work experience, internships, certifications, and achievements.
  - Resume upload card with Gemini configuration status, loading skeletons, error banners, and save/upload feedback.
