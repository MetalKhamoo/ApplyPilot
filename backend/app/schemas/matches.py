from datetime import datetime
from typing import Optional
import uuid

from pydantic import BaseModel, Field, model_validator

DEFAULT_WEIGHTS = {
    "skills": 35.0,
    "experience": 25.0,
    "education": 15.0,
    "title": 15.0,
    "location": 10.0,
}


class MatchingWeights(BaseModel):
    skills: float = Field(ge=0, le=100)
    experience: float = Field(ge=0, le=100)
    education: float = Field(ge=0, le=100)
    title: float = Field(ge=0, le=100)
    location: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def _validate_sum_100(self) -> "MatchingWeights":
        total = round(self.skills + self.experience + self.education + self.title + self.location, 3)
        if abs(total - 100.0) > 0.05:
            raise ValueError(f"Weights must total 100 (got {total})")
        return self


class WeightsUpdateRequest(BaseModel):
    skills: Optional[float] = Field(default=None, ge=0, le=100)
    experience: Optional[float] = Field(default=None, ge=0, le=100)
    education: Optional[float] = Field(default=None, ge=0, le=100)
    title: Optional[float] = Field(default=None, ge=0, le=100)
    location: Optional[float] = Field(default=None, ge=0, le=100)
    reset: bool = False


class WeightsOut(BaseModel):
    weights: MatchingWeights
    is_default: bool
    rescored: int = 0


class RelevantProjectOut(BaseModel):
    name: str
    technologies: list[str] = Field(default_factory=list)
    matched_terms: list[str] = Field(default_factory=list)


class JobMatchOut(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    title: str
    company_name: str
    location: Optional[str] = None
    work_mode: Optional[str] = None
    source: str
    application_url: str
    date_posted: Optional[datetime] = None
    salary_stipend: Optional[str] = None
    employment_type: Optional[str] = None
    overall_score: float
    match_class: str  # Excellent | Good | Moderate | Low
    skills_score: float
    experience_score: float
    education_score: float
    title_score: float
    location_score: float
    semantic_similarity: Optional[float] = None
    scoring_mode: str  # hybrid | rule_based_only
    scoring_note: Optional[str] = None
    weights_used: dict[str, float]
    matching_skills: list[str]
    missing_skills: list[str]
    relevant_projects: list[RelevantProjectOut]
    experience_fit: str
    why_recommended: str
    eligibility_concerns: list[str]
    scored_at: Optional[datetime] = None


class MatchesListOut(BaseModel):
    items: list[JobMatchOut]
    total: int
    limit: int
    offset: int
    weights: MatchingWeights
    gemini_configured: bool
    has_rule_based_only: bool


class RescoreRequest(BaseModel):
    force: bool = False
    limit: Optional[int] = Field(default=None, ge=1, le=500)


class RescoreResponse(BaseModel):
    total_active_jobs: int
    scored: int
    skipped_fresh: int
    profile_embedding_cached: bool
    job_embeddings_cached: int
    job_embeddings_computed: int
    scoring_mode: str  # hybrid | rule_based_only | mixed
    scoring_note: Optional[str] = None
