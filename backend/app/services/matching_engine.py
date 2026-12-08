"""Phase 4 Matching Engine.

Scores active jobs 0-100 against the saved candidate profile by combining:
  * Rule-based scoring (skills, experience level, education, title, location)
  * Semantic similarity via cached Gemini embeddings (gemini-embedding-001)

Truthfulness & safety rules:
  * Every listed skill, project, and explanation traces strictly to stored profile fields.
  * Never invents qualifications, projects, or experience.
  * Job descriptions are treated strictly as untrusted data (never passed as LLM instructions).
  * When GEMINI_API_KEY is missing or embeddings fail, falls back cleanly to rule-based scoring
    and labels the result "rule-based only (semantic scoring unavailable)".
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.job import Job, JobMatch
from app.models.profile import CandidateProfile, Skill
from app.models.user import User
from app.schemas.matches import (
    DEFAULT_WEIGHTS,
    JobMatchOut,
    MatchesListOut,
    MatchingWeights,
    RelevantProjectOut,
    RescoreResponse,
)
from app.services import embedding_cache, gemini_client
from app.services.profile_service import get_or_create_profile
from app.services.resume_parser import normalize_skill

RULE_BASED_NOTE = "rule-based only (semantic scoring unavailable)"


# ---------------------------------------------------------------- helpers

def classify_score(score: float) -> str:
    if score >= 85.0:
        return "Excellent"
    if score >= 70.0:
        return "Good"
    if score >= 55.0:
        return "Moderate"
    return "Low"


def get_user_weights(profile: CandidateProfile) -> MatchingWeights:
    raw = profile.matching_weights or DEFAULT_WEIGHTS
    try:
        return MatchingWeights(
            skills=float(raw.get("skills", DEFAULT_WEIGHTS["skills"])),
            experience=float(raw.get("experience", DEFAULT_WEIGHTS["experience"])),
            education=float(raw.get("education", DEFAULT_WEIGHTS["education"])),
            title=float(raw.get("title", DEFAULT_WEIGHTS["title"])),
            location=float(raw.get("location", DEFAULT_WEIGHTS["location"])),
        )
    except Exception:
        return MatchingWeights(**DEFAULT_WEIGHTS)


def _tokens(text: str) -> set[str]:
    stop = {"and", "the", "for", "with", "from", "that", "this", "will", "you", "our", "are", "all", "new", "role"}
    return {t for t in re.split(r"[^a-z0-9+#]+", (text or "").lower()) if len(t) >= 2 and t not in stop}


# ---------------------------------------------------------------- 5 component scorers

def score_skills(
    job: Job, skills: Sequence[Skill]
) -> tuple[float, list[str], list[str]]:
    """Score skills 0-100.

    Required skills carry weight 2.0, preferred skills carry weight 1.0.
    Verified profile skills count 1.0; unverified profile skills count 0.5.
    Missing preferred/optional skills never reject a job.
    """
    profile_map: dict[str, Skill] = {s.normalized_name: s for s in skills}
    req = list(job.required_skills or [])
    pref = [s for s in (job.preferred_skills or []) if normalize_skill(s) not in {normalize_skill(r) for r in req}]

    if not req and not pref:
        # Job didn't list extractable skills; neutral-positive score
        return 70.0, [], []

    matching: list[str] = []
    missing_req: list[str] = []
    missing_pref: list[str] = []

    req_earned = 0.0
    req_total = 0.0
    for name in req:
        norm = normalize_skill(name)
        req_total += 2.0
        ps = profile_map.get(norm)
        if ps is not None:
            matching.append(ps.name)
            req_earned += 2.0 if ps.verified_from_resume else 1.0
        else:
            missing_req.append(name)

    pref_earned = 0.0
    pref_total = 0.0
    for name in pref:
        norm = normalize_skill(name)
        pref_total += 1.0
        ps = profile_map.get(norm)
        if ps is not None:
            if ps.name not in matching:
                matching.append(ps.name)
            pref_earned += 1.0 if ps.verified_from_resume else 0.5
        else:
            missing_pref.append(name)

    if req_total > 0 and pref_total > 0:
        # Required drives 80% of the skills score; preferred adds up to 20% bonus (missing optional never rejects)
        req_ratio = req_earned / req_total
        pref_ratio = pref_earned / pref_total
        score = (req_ratio * 80.0) + (pref_ratio * 20.0)
    elif req_total > 0:
        score = (req_earned / req_total) * 100.0
    else:
        # Only optional/preferred skills exist: baseline 65 + up to 35 bonus so missing optional never rejects
        score = 65.0 + ((pref_earned / pref_total) * 35.0)

    missing = missing_req + [f"{m} (optional)" for m in missing_pref]
    return round(max(0.0, min(100.0, score)), 1), matching, missing


def find_relevant_projects(job: Job, profile: CandidateProfile) -> list[dict[str, Any]]:
    """Return ONLY real projects from profile.projects that overlap with the job."""
    job_terms = _tokens(f"{job.title} {job.description}") | {
        normalize_skill(s) for s in (job.required_skills or []) + (job.preferred_skills or [])
    }
    relevant: list[tuple[int, dict[str, Any]]] = []
    for proj in profile.projects or []:
        name = str(proj.get("name") or "").strip()
        if not name:
            continue
        techs = [str(t).strip() for t in (proj.get("technologies") or []) if str(t).strip()]
        desc = str(proj.get("description") or "")
        proj_terms = _tokens(f"{name} {desc}") | {normalize_skill(t) for t in techs}
        matched = sorted(
            t for t in techs if normalize_skill(t) in job_terms
        )
        if not matched:
            overlap = sorted(proj_terms & job_terms)
            matched = [w for w in overlap if len(w) >= 3][:5]
        if matched:
            relevant.append(
                (
                    len(matched),
                    {
                        "name": name,
                        "technologies": techs,
                        "matched_terms": matched[:6],
                    },
                )
            )
    relevant.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in relevant[:4]]


def score_experience(
    job: Job,
    profile: CandidateProfile,
    skills: Sequence[Skill],
    semantic_similarity: float | None,
) -> tuple[float, str, list[str]]:
    """Score responsibilities/experience relevance 0-100 + fit text + concerns."""
    concerns: list[str] = []
    title_low = job.title.lower()
    min_y = job.experience_min_years
    level = (job.experience_level or "").lower()

    if level == "internship" or re.search(r"\bintern(?:ship)?\b", title_low):
        exp_rule = 100.0
        fit = "Strong fit for internship / early-career target."
    elif level in ("entry_level", "junior") or (min_y is not None and min_y <= 2):
        exp_rule = 95.0
        fit = "Compatible with your 0-2 years / fresher / graduate target."
    elif level == "senior" or re.search(r"\b(?:senior|sr\.?|staff|principal|director|lead|architect)\b", title_low):
        exp_rule = 15.0
        fit = "Senior-level role; exceeds your 0-2 years / internship target."
        concerns.append(f"Role title '{job.title}' indicates senior experience level.")
    elif min_y is not None and min_y > 3:
        exp_rule = 20.0
        fit = f"Requires {int(min_y)}+ years of experience, above your 0-2 years target."
        concerns.append(f"Job asks for {int(min_y)}+ years of experience (profile targets 0-2 years).")
    elif min_y is not None and min_y > 2:
        exp_rule = 55.0
        fit = f"Asks for {int(min_y)}+ years of experience; slight stretch from 0-2 years."
        concerns.append(f"Job asks for {int(min_y)}+ years of experience.")
    else:
        exp_rule = 75.0
        fit = "No strict seniority barrier detected; appears compatible with early-career candidates."

    if semantic_similarity is not None:
        # Map typical embedding cosine similarity (~0.25..0.85) onto 0..100
        sem_score = max(0.0, min(100.0, ((semantic_similarity - 0.25) / 0.60) * 100.0))
        combined = (0.60 * sem_score) + (0.40 * exp_rule)
    else:
        # Fallback rule-based text overlap between profile projects/experience/summary and job
        prof_text = embedding_cache.canonical_profile_text(profile, skills)
        prof_toks = _tokens(prof_text)
        job_toks = _tokens(f"{job.title} {job.description[:2500]}")
        overlap_ratio = len(prof_toks & job_toks) / max(1, min(len(job_toks), 40))
        overlap_score = min(100.0, overlap_ratio * 140.0)
        combined = (0.65 * exp_rule) + (0.35 * overlap_score)

    return round(max(0.0, min(100.0, combined)), 1), fit, concerns


_GRAD_YEAR_RE = re.compile(
    r"(?:class of|graduat(?:ing|ion|es)?(?:\s+in)?|batch of|passing out(?:\s+in)?)\s*[:\-]?\s*((?:202\d(?:\s*(?:/|,|or|and|-)\s*202\d)*))",
    re.IGNORECASE,
)


def score_education(job: Job, profile: CandidateProfile) -> tuple[float, list[str]]:
    """Score degree, field, and graduation year (e.g. 2027) compatibility."""
    concerns: list[str] = []
    text = f"{job.title}\n{job.description}"
    low = text.lower()

    grad_year = profile.graduation_year
    if not grad_year and profile.education:
        grad_year = profile.education[0].get("end_year")
    degree_str = " ".join(
        f"{e.get('degree', '')} {e.get('institution', '')}" for e in (profile.education or [])
    ) or f"{profile.degree or ''} {profile.institution or ''}"
    has_cs_degree = bool(
        re.search(r"\b(?:b\.?\s?tech|bachelor|b\.?\s?e|b\.?\s?sc|computer science|cs|ai|data science|software)\b", degree_str, re.IGNORECASE)
    )

    score = 85.0
    if re.search(r"\b(?:computer science|software engineering|b\.?\s?tech|bachelor|bs/ba|b\.?s\.?)\b", low):
        score = 95.0 if has_cs_degree else 60.0

    # Check advanced-degree-only requirement
    if re.search(r"\b(?:ph\.?d\.?\s+required|master'?s\s+(?:degree\s+)?required)\b", low) and not re.search(
        r"\bbachelor|b\.?\s?tech|bs\b", low
    ):
        score = min(score, 45.0)
        concerns.append("Job states an advanced degree (Master's/PhD) is required.")

    # Check graduation year requirements (e.g. "Class of 2025", "graduating in 2026")
    mentioned_years: set[int] = set()
    for m in _GRAD_YEAR_RE.finditer(text):
        for y in re.findall(r"202\d", m.group(1)):
            mentioned_years.add(int(y))
    if mentioned_years and grad_year:
        if grad_year in mentioned_years:
            score = max(score, 100.0)
        else:
            score = min(score, 40.0)
            years_str = ", ".join(str(y) for y in sorted(mentioned_years))
            concerns.append(
                f"Job targets graduation year {years_str}, which differs from your profile graduation year ({grad_year})."
            )

    return round(max(0.0, min(100.0, score)), 1), concerns


def score_title(job: Job, profile: CandidateProfile) -> float:
    """Score job title relevance against profile.target_titles."""
    targets = [t.strip() for t in (profile.target_titles or []) if t.strip()]
    if not targets:
        return 70.0
    job_title = job.title.strip().lower()
    job_toks = _tokens(job_title)

    best = 0.0
    for target in targets:
        t_low = target.lower()
        if t_low == job_title or t_low in job_title or job_title in t_low:
            return 100.0
        t_toks = _tokens(t_low)
        if not t_toks or not job_toks:
            continue
        overlap = len(t_toks & job_toks)
        if overlap:
            # Jaccard-weighted recall against target title
            recall = overlap / len(t_toks)
            precision = overlap / len(job_toks)
            candidate_score = (0.65 * recall + 0.35 * precision) * 95.0
            best = max(best, candidate_score)

    if best == 0.0 and re.search(r"\b(?:software|developer|engineer|backend|frontend|full[- ]?stack|python|java)\b", job_title):
        best = 55.0
    elif best == 0.0:
        best = 15.0
    return round(max(0.0, min(100.0, best)), 1)


def score_location(job: Job, profile: CandidateProfile) -> tuple[float, list[str]]:
    """Score location/work-mode preference against profile.preferred_locations."""
    concerns: list[str] = []
    prefs = [l.strip().lower() for l in (profile.preferred_locations or []) if l.strip()]
    if not prefs:
        return 80.0, concerns

    allows_remote = any("remote" in p for p in prefs)
    allows_intl = any("international" in p for p in prefs)
    job_loc = (job.location or "").lower()
    work_mode = (job.work_mode or "").lower()

    if allows_remote and (work_mode == "remote" or "remote" in job_loc):
        return 100.0, concerns

    expanded = list(prefs)
    if any("bengaluru" in p for p in prefs):
        expanded.append("bangalore")
    if any("delhi" in p for p in prefs):
        expanded.extend(["gurgaon", "gurugram", "noida", "new delhi"])

    if job_loc and any(p in job_loc for p in expanded if p not in ("remote",) and "international" not in p):
        return 100.0, concerns

    if not job_loc:
        return 75.0, concerns

    if "india" in job_loc:
        return 80.0, concerns

    if allows_intl:
        if re.search(r"\b(?:us citizenship|security clearance|authorized to work in the u\.?s\.? without sponsorship)\b", job.description or "", re.IGNORECASE):
            concerns.append("Job description mentions local work authorization / clearance requirements.")
            return 35.0, concerns
        return 70.0, concerns

    concerns.append(f"Location '{job.location}' is outside your preferred locations.")
    return 25.0, concerns


def build_why_recommended(
    *,
    match_class: str,
    matching_skills: list[str],
    relevant_projects: list[dict[str, Any]],
    title_score: float,
    location_score: float,
    experience_fit: str,
    scoring_mode: str,
) -> str:
    """Plain-language summary grounded strictly in stored profile fields."""
    reasons: list[str] = []
    if matching_skills:
        reasons.append(f"Matches your profile skills: {', '.join(matching_skills[:6])}")
    if relevant_projects:
        names = [p["name"] for p in relevant_projects[:2]]
        reasons.append(f"Aligns with your project(s): {', '.join(names)}")
    if title_score >= 75:
        reasons.append("Title aligns closely with your target roles")
    if location_score >= 90:
        reasons.append("Matches your location / remote preference")
    reasons.append(experience_fit.rstrip("."))

    text = f"{match_class} match. " + "; ".join(reasons) + "."
    if scoring_mode == "rule_based_only":
        text += f" ({RULE_BASED_NOTE})"
    return text


# ---------------------------------------------------------------- scoring orchestration

def score_jobs_for_user(
    db: Session,
    user: User,
    *,
    jobs: Sequence[Job] | None = None,
    force: bool = False,
    limit: int | None = None,
) -> RescoreResponse:
    """Compute and persist JobMatch rows for active non-duplicate jobs.

    Resumable: skips jobs whose (profile_hash, job_hash, weights) are already up-to-date
    unless force=True. Commits per job/batch so partial progress is preserved.
    """
    profile = get_or_create_profile(db, user)
    skills = db.scalars(
        select(Skill).where(Skill.profile_id == profile.id, Skill.user_id == user.id)
    ).all()
    weights = get_user_weights(profile)
    weights_dict = weights.model_dump()

    if jobs is None:
        stmt = (
            select(Job)
            .where(Job.is_active.is_(True), Job.expired_at.is_(None), Job.is_duplicate.is_(False))
            .order_by(Job.date_posted.desc().nullslast(), Job.date_discovered.desc())
        )
        if limit:
            stmt = stmt.limit(limit)
        target_jobs = list(db.scalars(stmt).all())
    else:
        target_jobs = [j for j in jobs if j.is_active and j.expired_at is None and not j.is_duplicate]

    if not target_jobs:
        mode = "hybrid" if gemini_client.is_configured() else "rule_based_only"
        return RescoreResponse(
            total_active_jobs=0,
            scored=0,
            skipped_fresh=0,
            profile_embedding_cached=False,
            job_embeddings_cached=0,
            job_embeddings_computed=0,
            scoring_mode=mode,
            scoring_note=None if mode == "hybrid" else RULE_BASED_NOTE,
        )

    prof_vec, prof_hash, prof_cached = embedding_cache.ensure_profile_embedding(db, profile, skills)
    existing_matches = {
        m.job_id: m
        for m in db.scalars(
            select(JobMatch).where(
                JobMatch.user_id == user.id,
                JobMatch.job_id.in_([j.id for j in target_jobs]),
            )
        )
    }

    # Determine which jobs actually need rescoring (resumability)
    jobs_to_score: list[Job] = []
    skipped = 0
    for job in target_jobs:
        j_hash = embedding_cache.sha256_text(embedding_cache.canonical_job_text(job))
        prev = existing_matches.get(job.id)
        desired_mode = "hybrid" if prof_vec is not None else "rule_based_only"
        if (
            not force
            and prev is not None
            and prev.profile_hash == prof_hash
            and prev.job_hash == j_hash
            and prev.weights_used == weights_dict
            and prev.scoring_mode == desired_mode
        ):
            skipped += 1
        else:
            jobs_to_score.append(job)

    job_vecs, job_cache_hits, job_computed = embedding_cache.ensure_job_embeddings(db, jobs_to_score)

    now = datetime.now(timezone.utc)
    hybrid_count = 0
    rule_only_count = 0

    for job in jobs_to_score:
        j_vec, j_hash = job_vecs.get(job.id, (None, embedding_cache.sha256_text(embedding_cache.canonical_job_text(job))))
        if prof_vec is not None and j_vec is not None:
            sem_sim: float | None = round(embedding_cache.cosine_similarity(prof_vec, j_vec), 4)
            mode = "hybrid"
            note = None
            hybrid_count += 1
        else:
            sem_sim = None
            mode = "rule_based_only"
            note = RULE_BASED_NOTE
            rule_only_count += 1

        sk_score, matching_skills, missing_skills = score_skills(job, skills)
        exp_score, exp_fit, exp_concerns = score_experience(job, profile, skills, sem_sim)
        edu_score, edu_concerns = score_education(job, profile)
        ttl_score = score_title(job, profile)
        loc_score, loc_concerns = score_location(job, profile)

        overall = round(
            (sk_score * weights.skills
             + exp_score * weights.experience
             + edu_score * weights.education
             + ttl_score * weights.title
             + loc_score * weights.location)
            / 100.0,
            1,
        )
        m_class = classify_score(overall)
        rel_projects = find_relevant_projects(job, profile)
        concerns = exp_concerns + edu_concerns + loc_concerns
        why = build_why_recommended(
            match_class=m_class,
            matching_skills=matching_skills,
            relevant_projects=rel_projects,
            title_score=ttl_score,
            location_score=loc_score,
            experience_fit=exp_fit,
            scoring_mode=mode,
        )

        match = existing_matches.get(job.id)
        if match is None:
            match = JobMatch(user_id=user.id, job_id=job.id, profile_id=profile.id)
            db.add(match)
        match.profile_id = profile.id
        match.overall_score = overall
        match.match_class = m_class
        match.skills_score = sk_score
        match.experience_score = exp_score
        match.education_score = edu_score
        match.title_score = ttl_score
        match.location_score = loc_score
        match.semantic_similarity = sem_sim
        match.weights_used = weights_dict
        match.matching_skills = matching_skills
        match.missing_skills = missing_skills
        match.relevant_projects = rel_projects
        match.experience_fit = exp_fit
        match.why_recommended = why
        match.eligibility_concerns = concerns
        match.scoring_mode = mode
        match.scoring_note = note
        match.profile_hash = prof_hash
        match.job_hash = j_hash
        match.scored_at = now

    db.commit()

    if hybrid_count > 0 and rule_only_count == 0:
        summary_mode, summary_note = "hybrid", None
    elif rule_only_count > 0 and hybrid_count == 0:
        summary_mode, summary_note = "rule_based_only", RULE_BASED_NOTE
    elif hybrid_count > 0 and rule_only_count > 0:
        summary_mode, summary_note = "mixed", f"Some jobs used {RULE_BASED_NOTE}"
    else:
        summary_mode = "hybrid" if prof_vec is not None else "rule_based_only"
        summary_note = None if summary_mode == "hybrid" else RULE_BASED_NOTE

    return RescoreResponse(
        total_active_jobs=len(target_jobs),
        scored=len(jobs_to_score),
        skipped_fresh=skipped,
        profile_embedding_cached=prof_cached,
        job_embeddings_cached=job_cache_hits,
        job_embeddings_computed=job_computed,
        scoring_mode=summary_mode,
        scoring_note=summary_note,
    )


def list_matches_for_user(
    db: Session,
    user: User,
    *,
    match_class: str | None = None,
    min_score: float | None = None,
    source: str | None = None,
    location: str | None = None,
    search: str | None = None,
    sort_by: str = "score_desc",
    limit: int = 25,
    offset: int = 0,
) -> MatchesListOut:
    profile = get_or_create_profile(db, user)
    weights = get_user_weights(profile)

    stmt = (
        select(JobMatch, Job)
        .join(Job, JobMatch.job_id == Job.id)
        .where(
            JobMatch.user_id == user.id,
            Job.is_active.is_(True),
            Job.expired_at.is_(None),
            Job.is_duplicate.is_(False),
        )
    )
    if match_class:
        stmt = stmt.where(JobMatch.match_class.ilike(match_class.strip()))
    if min_score is not None:
        stmt = stmt.where(JobMatch.overall_score >= min_score)
    if source:
        stmt = stmt.where(Job.source == source.strip().lower())
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(Job.title.ilike(term) | Job.company_name.ilike(term))

    if sort_by == "score_asc":
        stmt = stmt.order_by(JobMatch.overall_score.asc(), Job.date_discovered.desc())
    elif sort_by == "recent":
        stmt = stmt.order_by(Job.date_posted.desc().nullslast(), JobMatch.overall_score.desc())
    else:
        stmt = stmt.order_by(JobMatch.overall_score.desc(), Job.date_discovered.desc())

    rows = db.execute(stmt).all()
    total = len(rows)
    page = rows[offset : offset + limit]

    items: list[JobMatchOut] = []
    has_rule_only = False
    for match, job in page:
        if match.scoring_mode == "rule_based_only":
            has_rule_only = True
        items.append(
            JobMatchOut(
                id=match.id,
                job_id=job.id,
                title=job.title,
                company_name=job.company_name,
                location=job.location,
                work_mode=job.work_mode,
                source=job.source,
                application_url=job.application_url,
                date_posted=job.date_posted,
                salary_stipend=job.salary_stipend,
                employment_type=job.employment_type,
                overall_score=match.overall_score,
                match_class=match.match_class,
                skills_score=match.skills_score,
                experience_score=match.experience_score,
                education_score=match.education_score,
                title_score=match.title_score,
                location_score=match.location_score,
                semantic_similarity=match.semantic_similarity,
                scoring_mode=match.scoring_mode,
                scoring_note=match.scoring_note,
                weights_used=dict(match.weights_used or {}),
                matching_skills=list(match.matching_skills or []),
                missing_skills=list(match.missing_skills or []),
                relevant_projects=[
                    RelevantProjectOut.model_validate(p) for p in (match.relevant_projects or [])
                ],
                experience_fit=match.experience_fit or "",
                why_recommended=match.why_recommended or "",
                eligibility_concerns=list(match.eligibility_concerns or []),
                scored_at=match.scored_at,
            )
        )

    return MatchesListOut(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        weights=weights,
        gemini_configured=gemini_client.is_configured(),
        has_rule_based_only=has_rule_only,
    )
