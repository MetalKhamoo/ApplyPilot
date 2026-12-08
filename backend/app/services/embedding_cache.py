"""Database-backed embedding cache for candidate profiles and jobs.

Embeddings are keyed by SHA-256 hash of canonical text + embedding model name.
Vectors are only recomputed when the profile/job text or model changes, and
committed per batch so interrupted runs resume cleanly.
"""

from __future__ import annotations

import hashlib
import logging
import math
from typing import Sequence

from sqlalchemy.orm import Session

from app.models.job import Job
from app.models.profile import CandidateProfile, Skill
from app.services import gemini_client

logger = logging.getLogger(__name__)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_profile_text(profile: CandidateProfile, skills: Sequence[Skill]) -> str:
    """Build deterministic text from stored profile fields only."""
    parts: list[str] = []
    if profile.headline:
        parts.append(f"Headline: {profile.headline}")
    if profile.summary:
        parts.append(f"Summary: {profile.summary}")
    if profile.target_titles:
        parts.append("Target Titles: " + ", ".join(profile.target_titles))
    if profile.experience_level:
        parts.append(f"Level: {profile.experience_level}")
    if skills:
        skill_strs = [
            f"{s.name} ({'verified' if s.verified_from_resume else 'unverified'})"
            for s in sorted(skills, key=lambda x: x.normalized_name)
        ]
        parts.append("Skills: " + ", ".join(skill_strs))
    for edu in profile.education or []:
        parts.append(
            f"Education: {edu.get('degree', '')} {edu.get('institution', '')} {edu.get('end_year', '')}".strip()
        )
    for proj in profile.projects or []:
        techs = ", ".join(proj.get("technologies") or [])
        parts.append(f"Project: {proj.get('name', '')} ({techs}) {proj.get('description', '')}".strip())
    for exp in (profile.experience or []) + (profile.internships or []):
        desc = " ".join(exp.get("description") or [])
        parts.append(f"Experience: {exp.get('title', '')} at {exp.get('company', '')} {desc}".strip())
    return "\n".join(p for p in parts if p).strip()[:6000]


def canonical_job_text(job: Job) -> str:
    """Build deterministic text from sanitized job fields."""
    parts = [f"Title: {job.title}", f"Company: {job.company_name}"]
    if job.location:
        parts.append(f"Location: {job.location}")
    if job.work_mode:
        parts.append(f"Work Mode: {job.work_mode}")
    if job.required_skills:
        parts.append("Required Skills: " + ", ".join(job.required_skills))
    if job.preferred_skills:
        parts.append("Preferred Skills: " + ", ".join(job.preferred_skills))
    if job.description:
        parts.append(job.description[:4500])
    return "\n".join(parts).strip()[:6000]


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Return cosine similarity clamped to [0.0, 1.0] for scoring."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    raw = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, raw))


def ensure_profile_embedding(
    db: Session,
    profile: CandidateProfile,
    skills: Sequence[Skill],
) -> tuple[list[float] | None, str, bool]:
    """Return (vector_or_None, profile_hash, cache_hit)."""
    text = canonical_profile_text(profile, skills)
    p_hash = sha256_text(text)
    model = gemini_client.embedding_model_name()

    if (
        profile.embedding
        and profile.embedding_hash == p_hash
        and profile.embedding_model == model
    ):
        return list(profile.embedding), p_hash, True

    if not gemini_client.is_configured():
        return None, p_hash, False

    try:
        vecs = gemini_client.embed_texts([text], batch_size=1, delay_seconds=0.0)
        vec = vecs[0]
        profile.embedding = vec
        profile.embedding_hash = p_hash
        profile.embedding_model = model
        db.add(profile)
        db.commit()
        return vec, p_hash, False
    except Exception:
        logger.warning("Profile embedding failed; falling back to rule-based scoring", exc_info=True)
        return None, p_hash, False


def ensure_job_embeddings(
    db: Session,
    jobs: Sequence[Job],
    *,
    batch_size: int = 20,
    delay_seconds: float = 0.5,
) -> tuple[dict[object, tuple[list[float] | None, str]], int, int]:
    """Ensure cached embeddings for a list of jobs.

    Commits after each batch so interrupted/rate-limited runs resume cleanly.
    Returns (map[job.id -> (vector_or_None, job_hash)], cache_hits, newly_computed).
    """
    model = gemini_client.embedding_model_name()
    result: dict[object, tuple[list[float] | None, str]] = {}
    to_compute: list[tuple[Job, str, str]] = []
    cache_hits = 0

    for job in jobs:
        text = canonical_job_text(job)
        j_hash = sha256_text(text)
        if job.embedding and job.embedding_hash == j_hash and job.embedding_model == model:
            result[job.id] = (list(job.embedding), j_hash)
            cache_hits += 1
        else:
            result[job.id] = (None, j_hash)
            to_compute.append((job, text, j_hash))

    if not to_compute or not gemini_client.is_configured():
        return result, cache_hits, 0

    newly_computed = 0
    for start in range(0, len(to_compute), max(1, batch_size)):
        chunk = to_compute[start : start + max(1, batch_size)]
        try:
            vecs = gemini_client.embed_texts(
                [item[1] for item in chunk],
                batch_size=len(chunk),
                delay_seconds=delay_seconds if start > 0 else 0.0,
            )
            for (job, _, j_hash), vec in zip(chunk, vecs):
                job.embedding = vec
                job.embedding_hash = j_hash
                job.embedding_model = model
                db.add(job)
                result[job.id] = (vec, j_hash)
                newly_computed += 1
            db.commit()  # persist batch so a later failure resumes from here
        except Exception:
            logger.warning(
                "Job embedding batch failed at offset %d; remaining jobs will use rule-based fallback",
                start,
                exc_info=True,
            )
            break

    return result, cache_hits, newly_computed
