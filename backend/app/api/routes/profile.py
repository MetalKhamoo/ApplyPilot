import hashlib
import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.profile import Resume
from app.models.user import User
from app.schemas.profile import ProfileOut, ProfileUpdate, ResumeUploadResponse
from app.services.llm_refine import refine_with_llm
from app.services.profile_service import (
    apply_resume,
    apply_update,
    build_profile_out,
    get_or_create_profile,
)
from app.services.resume_parser import parse_resume
from app.services.resume_validation import (
    ResumeValidationError,
    safe_display_filename,
    validate_and_extract,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/profile", tags=["profile"])


def _rescore_existing_matches_safe(db: Session, user: User) -> None:
    """Rescore jobs already matched for this user when their profile changes."""
    from sqlalchemy import select
    from app.models.job import Job, JobMatch
    from app.services.matching_engine import score_jobs_for_user

    try:
        matched_jobs = db.scalars(
            select(Job)
            .join(JobMatch, JobMatch.job_id == Job.id)
            .where(JobMatch.user_id == user.id, Job.is_active.is_(True), Job.expired_at.is_(None))
        ).all()
        if matched_jobs:
            score_jobs_for_user(db, user, jobs=matched_jobs, force=False)
    except Exception:
        logger.warning("Automatic rescore after profile update failed", exc_info=True)


@router.get("", response_model=ProfileOut)
def get_profile(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> ProfileOut:
    """Return the current user's profile, creating the seeded profile on first access."""
    profile = get_or_create_profile(db, current_user)
    return build_profile_out(db, current_user, profile)


@router.put("", response_model=ProfileOut)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProfileOut:
    profile = get_or_create_profile(db, current_user)
    apply_update(db, current_user, profile, payload)
    db.commit()
    db.refresh(profile)
    _rescore_existing_matches_safe(db, current_user)
    return build_profile_out(db, current_user, profile)


@router.post("/resume", response_model=ResumeUploadResponse, status_code=201)
@limiter.limit("10/minute")
def upload_resume(
    request: Request,
    file: UploadFile = File(...),
    overwrite: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeUploadResponse:
    settings = get_settings()
    data = file.file.read(settings.max_resume_bytes + 1)  # never buffer more than limit + 1 byte
    try:
        validated = validate_and_extract(file.filename, data, settings.max_resume_bytes)
    except ResumeValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    # Extraction: rules first, optional Gemini refinement. Resume text is only ever treated as data.
    parsed = parse_resume(validated.text)
    parsed, llm_status = refine_with_llm(validated.text, parsed)

    profile = get_or_create_profile(db, current_user)

    # Store under a server-generated name inside the user's own directory.
    relative = f"{current_user.id}/{uuid.uuid4().hex}.{validated.kind}"
    root = Path(settings.upload_dir).resolve()
    target = (root / relative).resolve()
    if root not in target.parents:
        raise HTTPException(status_code=400, detail="Invalid storage path")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(validated.data)

    try:
        db.execute(
            update(Resume).where(Resume.user_id == current_user.id).values(is_primary=False)
        )
        resume = Resume(
            user_id=current_user.id,
            profile_id=profile.id,
            title=safe_display_filename(file.filename),
            original_filename=safe_display_filename(file.filename),
            storage_path=relative,
            mime_type=validated.mime_type,
            file_size_bytes=len(validated.data),
            sha256_hash=hashlib.sha256(validated.data).hexdigest(),
            raw_text=validated.text,
            parsed_data=parsed,
            is_primary=True,
        )
        db.add(resume)
        db.flush()
        applied, verified = apply_resume(db, current_user, profile, resume, parsed, overwrite=overwrite)
        db.commit()
    except Exception:
        db.rollback()
        target.unlink(missing_ok=True)
        logger.exception("Resume upload failed")
        raise HTTPException(status_code=500, detail="Could not save the resume") from None

    db.refresh(profile)
    _rescore_existing_matches_safe(db, current_user)
    return ResumeUploadResponse(
        profile=build_profile_out(db, current_user, profile),
        applied_fields=applied,
        verified_skills=verified,
        extracted_counts={
            key: len(parsed.get(key) or [])
            for key in ("education", "skills", "projects", "experience", "internships", "certifications", "achievements")
        },
        llm_status=llm_status,
    )
