from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.rate_limit import limiter
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.matches import (
    DEFAULT_WEIGHTS,
    MatchesListOut,
    MatchingWeights,
    RescoreRequest,
    RescoreResponse,
    WeightsOut,
    WeightsUpdateRequest,
)
from app.services.matching_engine import (
    get_user_weights,
    list_matches_for_user,
    score_jobs_for_user,
)
from app.services.profile_service import get_or_create_profile

router = APIRouter(tags=["matches"])


@router.get("/api/jobs/matches", response_model=MatchesListOut)
def get_job_matches(
    match_class: Optional[str] = Query(default=None, pattern=r"^(Excellent|Good|Moderate|Low)$"),
    min_score: Optional[float] = Query(default=None, ge=0, le=100),
    source: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    sort_by: str = Query(default="score_desc", pattern=r"^(score_desc|score_asc|recent)$"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MatchesListOut:
    """List ranked job matches for the authenticated user (excludes expired jobs)."""
    return list_matches_for_user(
        db,
        current_user,
        match_class=match_class,
        min_score=min_score,
        source=source,
        location=location,
        search=search,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )


@router.post("/api/matches/rescore", response_model=RescoreResponse)
@limiter.limit("10/minute")
def rescore_matches(
    request: Request,
    payload: RescoreRequest = RescoreRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RescoreResponse:
    """Score or rescore active jobs for the current user (resumable with embedding cache)."""
    return score_jobs_for_user(db, current_user, force=payload.force, limit=payload.limit)


@router.get("/api/matches/weights", response_model=WeightsOut)
def get_weights(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WeightsOut:
    profile = get_or_create_profile(db, current_user)
    weights = get_user_weights(profile)
    return WeightsOut(
        weights=weights,
        is_default=weights.model_dump() == DEFAULT_WEIGHTS,
        rescored=0,
    )


@router.put("/api/matches/weights", response_model=WeightsOut)
def update_weights(
    payload: WeightsUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WeightsOut:
    profile = get_or_create_profile(db, current_user)
    if payload.reset:
        next_weights = MatchingWeights(**DEFAULT_WEIGHTS)
    else:
        current = get_user_weights(profile).model_dump()
        for key in DEFAULT_WEIGHTS:
            val = getattr(payload, key)
            if val is not None:
                current[key] = val
        try:
            next_weights = MatchingWeights(**current)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    profile.matching_weights = next_weights.model_dump()
    db.add(profile)
    db.commit()

    # Trigger rescoring with the updated weights
    res = score_jobs_for_user(db, current_user, force=False)
    return WeightsOut(
        weights=next_weights,
        is_default=next_weights.model_dump() == DEFAULT_WEIGHTS,
        rescored=res.scored,
    )
