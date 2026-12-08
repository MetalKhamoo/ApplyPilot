"""Profile seeding, resume application, and updates. Every function is scoped to one user."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.profile import CandidateProfile, Resume, Skill
from app.models.user import User
from app.schemas.profile import (
    CertificationItem,
    EducationItem,
    ExperienceItem,
    LlmStatus,
    ProfileOut,
    ProfileUpdate,
    ProjectItem,
    ResumeOut,
    SkillOut,
)
from app.services import gemini_client
from app.services.resume_parser import SEED_SKILLS, normalize_skill, skill_in_text

# Seed from RULES.md "Candidate seed profile". Editable; skills start unverified.
SEED_DEGREE = "BTech Computer Science (AI & Data Science)"
SEED_INSTITUTION = "STME NMIMS Navi Mumbai"
SEED_GRADUATION_YEAR = 2027
SEED_TITLES = [
    "Software Engineer Intern", "Software Developer Intern", "Backend Developer Intern",
    "Full Stack Developer Intern", "Frontend Developer Intern", "Graduate Software Engineer",
    "Associate Software Engineer", "Application Developer", "Java Developer", "Python Developer",
    "Software Engineer", "Graduate Trainee (Technology)", "Technical Intern",
]
SEED_LOCATIONS = [
    "Mumbai", "Navi Mumbai", "Pune", "Bengaluru", "Hyderabad", "Delhi NCR", "Remote",
    "International (where eligible)",
]
SEED_LEVEL = "Internships, freshers, graduate roles (0-2 years)"


def get_or_create_profile(db: Session, user: User) -> CandidateProfile:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if profile is not None:
        return profile
    profile = CandidateProfile(
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        degree=SEED_DEGREE,
        institution=SEED_INSTITUTION,
        graduation_year=SEED_GRADUATION_YEAR,
        education=[
            EducationItem(
                degree=SEED_DEGREE, institution=SEED_INSTITUTION, end_year=SEED_GRADUATION_YEAR
            ).model_dump()
        ],
        target_titles=list(SEED_TITLES),
        preferred_locations=list(SEED_LOCATIONS),
        experience_level=SEED_LEVEL,
        is_seeded=True,
    )
    db.add(profile)
    db.flush()
    for name in SEED_SKILLS:
        db.add(
            Skill(
                user_id=user.id,
                profile_id=profile.id,
                name=name,
                normalized_name=normalize_skill(name),
                verified_from_resume=False,
                source="seed",
            )
        )
    db.commit()
    db.refresh(profile)
    return profile


def latest_resume(db: Session, user: User) -> Resume | None:
    return db.scalar(
        select(Resume)
        .where(Resume.user_id == user.id)
        .order_by(Resume.created_at.desc(), Resume.id)
        .limit(1)
    )


def _items(model: type, raw: Any) -> list[dict[str, Any]]:
    """Coerce stored/extracted dicts into a schema; invalid entries are dropped."""
    out = []
    for item in raw or []:
        try:
            out.append(model.model_validate(item).model_dump())
        except ValidationError:
            continue
    return out


def build_profile_out(db: Session, user: User, profile: CandidateProfile) -> ProfileOut:
    skills = db.scalars(
        select(Skill).where(Skill.profile_id == profile.id, Skill.user_id == user.id).order_by(Skill.created_at, Skill.name)
    ).all()
    seed_order = {name: i for i, name in enumerate(SEED_SKILLS)}
    skills = sorted(skills, key=lambda s: (seed_order.get(s.name, len(seed_order)), s.name.lower()))
    resume = latest_resume(db, user)
    configured = gemini_client.is_configured()
    return ProfileOut(
        full_name=profile.full_name or "",
        email=profile.email or "",
        phone=profile.phone or "",
        headline=profile.headline or "",
        summary=profile.summary or "",
        education=_items(EducationItem, profile.education),
        skills=[
            SkillOut(id=s.id, name=s.name, verified=s.verified_from_resume, source=s.source)
            for s in skills
        ],
        projects=_items(ProjectItem, profile.projects),
        experience=_items(ExperienceItem, profile.experience),
        internships=_items(ExperienceItem, profile.internships),
        certifications=_items(CertificationItem, profile.certifications),
        achievements=list(profile.achievements or []),
        target_titles=list(profile.target_titles or []),
        preferred_locations=list(profile.preferred_locations or []),
        experience_level=profile.experience_level or "",
        links={k: str(v) for k, v in (profile.links or {}).items()},
        resume=ResumeOut(
            id=resume.id,
            filename=resume.original_filename,
            mime_type=resume.mime_type,
            size_bytes=resume.file_size_bytes,
            uploaded_at=resume.created_at,
        )
        if resume
        else None,
        llm=LlmStatus(
            configured=configured,
            message="Gemini refinement enabled" if configured else "Not configured (rule-based extraction only)",
        ),
        is_seeded=profile.is_seeded,
    )


def apply_resume(
    db: Session,
    user: User,
    profile: CandidateProfile,
    resume: Resume,
    parsed: dict[str, Any],
    overwrite: bool = False,
) -> tuple[list[str], list[str]]:
    """Merge extraction into the profile without inventing anything. Returns (applied_fields, verified_skills)."""
    applied: list[str] = []

    for field, key in (("full_name", "name"), ("email", "email"), ("phone", "phone"), ("summary", "summary")):
        if parsed.get(key) and (overwrite or not getattr(profile, field)):
            setattr(profile, field, str(parsed[key])[:2000])
            applied.append(field)

    links = dict(profile.links or {})
    for name, url in (parsed.get("links") or {}).items():
        if overwrite or name not in links:
            links[name] = url
            if "links" not in applied:
                applied.append("links")
    profile.links = links

    education = _items(EducationItem, parsed.get("education"))
    if education and (overwrite or profile.is_seeded or not profile.education):
        profile.education = education
        first = education[0]
        profile.degree = first["degree"] or profile.degree
        profile.institution = first["institution"] or profile.institution
        profile.graduation_year = first["end_year"] or profile.graduation_year
        applied.append("education")

    for field, model in (
        ("projects", ProjectItem),
        ("experience", ExperienceItem),
        ("internships", ExperienceItem),
        ("certifications", CertificationItem),
    ):
        items = _items(model, parsed.get(field))
        if items and (overwrite or not getattr(profile, field)):
            setattr(profile, field, items)
            applied.append(field)
    achievements = [a for a in parsed.get("achievements") or [] if isinstance(a, str) and a.strip()]
    if achievements and (overwrite or not profile.achievements):
        profile.achievements = achievements[:30]
        applied.append("achievements")

    # Skills: verified only when found in this resume's text. Never demoted by an upload.
    raw_text = resume.raw_text or ""
    existing = {
        s.normalized_name: s
        for s in db.scalars(select(Skill).where(Skill.profile_id == profile.id, Skill.user_id == user.id))
    }
    verified: list[str] = []
    for skill in existing.values():
        if not skill.verified_from_resume and skill_in_text(skill.name, raw_text):
            skill.verified_from_resume = True
            verified.append(skill.name)
    for name in parsed.get("skills") or []:
        norm = normalize_skill(str(name))
        if not norm or norm in existing:
            continue
        db.add(
            Skill(
                user_id=user.id,
                profile_id=profile.id,
                name=str(name).strip()[:120],
                normalized_name=norm[:120],
                verified_from_resume=True,
                source="resume",
            )
        )
        existing[norm] = None  # type: ignore[assignment]
        verified.append(str(name).strip())
    if verified:
        applied.append("skills")
    db.add(profile)
    return applied, verified


_JSON_FIELDS = ("education", "projects", "experience", "internships", "certifications")


def apply_update(db: Session, user: User, profile: CandidateProfile, payload: ProfileUpdate) -> None:
    data = payload.model_dump(exclude_unset=True)
    skills = data.pop("skills", None)
    for field, value in data.items():
        if value is None:
            continue
        setattr(profile, field, value)
    if data.get("education"):
        first = data["education"][0]
        profile.degree = first["degree"] or None
        profile.institution = first["institution"] or None
        profile.graduation_year = first["end_year"]
    profile.is_seeded = False  # the user has edited the profile

    if skills is not None:
        resume = latest_resume(db, user)
        raw_text = (resume.raw_text if resume else "") or ""
        existing = {
            s.normalized_name: s
            for s in db.scalars(select(Skill).where(Skill.profile_id == profile.id, Skill.user_id == user.id))
        }
        wanted: dict[str, str] = {}
        for item in skills:
            name = item["name"].strip()
            if name:
                wanted.setdefault(normalize_skill(name), name)
        for norm, skill in existing.items():
            if norm not in wanted:
                db.delete(skill)
        for norm, name in wanted.items():
            if norm in existing:
                continue  # keep existing flags; clients can never set `verified`
            db.add(
                Skill(
                    user_id=user.id,
                    profile_id=profile.id,
                    name=name[:120],
                    normalized_name=norm[:120],
                    verified_from_resume=bool(raw_text) and skill_in_text(name, raw_text),
                    source="manual",
                )
            )
    db.add(profile)
