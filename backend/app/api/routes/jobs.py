import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.rate_limit import limiter
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.discovery import (
    DiscoverRequest,
    DiscoverResponse,
    JobDetailOut,
    JobsListOut,
)
from app.services.discovery_service import (
    get_job_detail,
    list_jobs,
    run_discovery,
)

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("", response_model=JobsListOut)
def get_jobs(
    source: Optional[str] = Query(default=None),
    work_mode: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    freshness_days: Optional[int] = Query(default=None, ge=1, le=365),
    relevant_only: bool = Query(default=False),
    include_expired: bool = Query(default=False),
    include_duplicates: bool = Query(default=False),
    company_id: Optional[uuid.UUID] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobsListOut:
    """List discovered jobs with filtering, freshness, profile relevance, and pagination."""
    return list_jobs(
        db,
        current_user,
        source=source,
        work_mode=work_mode,
        location=location,
        search=search,
        freshness_days=freshness_days,
        relevant_only=relevant_only,
        include_expired=include_expired,
        include_duplicates=include_duplicates,
        company_id=company_id,
        limit=limit,
        offset=offset,
    )


@router.post("/discover", response_model=DiscoverResponse)
@limiter.limit("10/minute")
def discover_jobs(
    request: Request,
    payload: DiscoverRequest = DiscoverRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DiscoverResponse:
    """Run job discovery across active connectors and watched companies."""
    return run_discovery(db, current_user, payload)


@router.get("/{job_id}", response_model=JobDetailOut)
def read_job(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobDetailOut:
    """Return full sanitized details for a single discovered job."""
    detail = get_job_detail(db, current_user, job_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return detail
