from datetime import datetime
from typing import Literal, Optional
import uuid

from pydantic import BaseModel, Field, field_validator

CompanyCategory = Literal[
    "product", "it_services", "startup", "fintech", "saas", "consulting", "other"
]
WatchlistSource = Literal["greenhouse", "lever", "ashby"]


class SourceStatusOut(BaseModel):
    source_name: str
    display_name: str
    status: str  # active | not_configured | unavailable
    reason: str
    requires_board_slug: bool = False
    total_runs: int = 0
    success_runs: int = 0
    failed_runs: int = 0
    reliability_score: float = 1.0
    last_run_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    last_error: Optional[str] = None


class JobSummaryOut(BaseModel):
    id: uuid.UUID
    company_id: Optional[uuid.UUID] = None
    title: str
    company_name: str
    location: Optional[str] = None
    work_mode: Optional[str] = None
    required_skills: list[str]
    preferred_skills: list[str]
    experience_level: Optional[str] = None
    experience_min_years: Optional[float] = None
    experience_max_years: Optional[float] = None
    salary_stipend: Optional[str] = None
    employment_type: Optional[str] = None
    date_posted: Optional[datetime] = None
    deadline: Optional[datetime] = None
    application_url: str
    source: str
    source_job_id: str
    date_discovered: datetime
    is_active: bool
    expired_at: Optional[datetime] = None
    is_duplicate: bool
    duplicate_of_job_id: Optional[uuid.UUID] = None
    is_relevant: bool = True
    match_score: Optional[float] = None
    match_class: Optional[str] = None
    scoring_mode: Optional[str] = None


class JobDetailOut(JobSummaryOut):
    description: str


class SearchHistoryItem(BaseModel):
    ran_at: str
    query: str = ""
    location: str = ""
    sources: list[str] = Field(default_factory=list)
    new_jobs: int = 0
    updated_jobs: int = 0
    expired_jobs: int = 0
    duplicates_flagged: int = 0


class JobsListOut(BaseModel):
    items: list[JobSummaryOut]
    total: int
    limit: int
    offset: int
    sources: list[SourceStatusOut]
    search_history: list[SearchHistoryItem]


class DiscoverRequest(BaseModel):
    sources: Optional[list[str]] = Field(default=None, max_length=10)
    query: str = Field(default="", max_length=120)
    location: str = Field(default="", max_length=120)
    max_per_source: int = Field(default=50, ge=1, le=100)


class SourceRunSummary(BaseModel):
    source: str
    status: str
    message: str
    fetched: int = 0
    new_jobs: int = 0
    updated_jobs: int = 0
    duplicates_flagged: int = 0
    expired_jobs: int = 0


class DiscoverResponse(BaseModel):
    total_new: int
    total_updated: int
    total_duplicates: int
    total_expired: int
    source_results: list[SourceRunSummary]
    sources: list[SourceStatusOut]


class WatchlistCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    source: WatchlistSource
    board_slug: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    category: CompanyCategory = "other"
    careers_url: Optional[str] = Field(default=None, max_length=512)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("careers_url")
    @classmethod
    def _validate_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        v = value.strip()
        if not v:
            return None
        if not (v.startswith("https://") or v.startswith("http://")):
            raise ValueError("careers_url must start with https:// or http://")
        return v


class CompanyJobSnippet(BaseModel):
    id: uuid.UUID
    title: str
    location: Optional[str] = None
    work_mode: Optional[str] = None
    date_posted: Optional[datetime] = None
    date_discovered: datetime
    application_url: str


class WatchlistCompanyOut(BaseModel):
    id: uuid.UUID  # watchlist id
    company_id: uuid.UUID
    name: str
    source: str
    board_slug: str
    category: str
    careers_url: Optional[str] = None
    notes: Optional[str] = None
    last_checked_at: Optional[datetime] = None
    active_jobs_count: int
    new_jobs_since_last_check: int
    latest_jobs: list[CompanyJobSnippet]
