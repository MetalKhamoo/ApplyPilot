import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.discovery import WatchlistCompanyOut, WatchlistCreateRequest
from app.services.discovery_service import (
    add_to_watchlist,
    delete_from_watchlist,
    list_watchlist_companies,
)

router = APIRouter(prefix="/api/companies", tags=["companies"])


@router.get("", response_model=list[WatchlistCompanyOut])
def get_companies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[WatchlistCompanyOut]:
    """List the current user's watched companies with opening counts and latest jobs."""
    return list_watchlist_companies(db, current_user)


@router.post("/watchlist", response_model=WatchlistCompanyOut, status_code=status.HTTP_201_CREATED)
def create_watchlist_entry(
    payload: WatchlistCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WatchlistCompanyOut:
    """Add or update a company in the current user's watchlist."""
    return add_to_watchlist(db, current_user, payload)


@router.delete("/watchlist/{watchlist_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_watchlist_entry(
    watchlist_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Remove a company from the current user's watchlist."""
    deleted = delete_from_watchlist(db, current_user, watchlist_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Watchlist entry not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
