from datetime import datetime
from typing import Any, Optional
import uuid

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Company(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normalized company directory entry."""

    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    careers_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    ats_provider: Mapped[Optional[str]] = mapped_column(String(80), index=True, nullable=True)
    ats_board_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    industry: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    hq_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    jobs: Mapped[list["Job"]] = relationship(back_populates="company")
    watchlists: Mapped[list["CompanyWatchlist"]] = relationship(
        back_populates="company",
        cascade="all, delete-orphan",
    )


class CompanyWatchlist(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-user watched company and ATS board configuration."""

    __tablename__ = "company_watchlists"
    __table_args__ = (
        UniqueConstraint("user_id", "company_id", name="uq_company_watchlists_user_company"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    ats_provider: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    board_slug: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="other", nullable=False)
    careers_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="watchlists")


class Job(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Discovered job posting with deduplication and expiry metadata."""

    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("source", "source_job_id", name="uq_jobs_source_source_job_id"),
        Index("ix_jobs_active_discovered", "is_active", "date_discovered"),
    )

    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    company_name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(255), index=True, nullable=True)
    work_mode: Mapped[Optional[str]] = mapped_column(String(40), index=True, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    preferred_skills: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    experience_level: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    experience_min_years: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    experience_max_years: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    salary_stipend: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    employment_type: Mapped[Optional[str]] = mapped_column(String(80), index=True, nullable=True)
    date_posted: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True, nullable=True)
    deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True, nullable=True)
    application_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    source: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    source_job_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    date_discovered: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
        nullable=False,
    )
    dedup_hash: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    duplicate_of_job_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    expired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    embedding: Mapped[Optional[list[float]]] = mapped_column(JSONB, nullable=True)
    embedding_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    embedding_model: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    company: Mapped[Optional["Company"]] = relationship(back_populates="jobs")
    skills: Mapped[list["JobSkill"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )
    matches: Mapped[list["JobMatch"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )


class JobSkill(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normalized required or preferred skill extracted from a job."""

    __tablename__ = "job_skills"
    __table_args__ = (
        UniqueConstraint("job_id", "normalized_name", "requirement_type", name="uq_job_skills_job_skill_type"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    skill_name: Mapped[str] = mapped_column(String(120), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    requirement_type: Mapped[str] = mapped_column(String(30), default="required", nullable=False)

    job: Mapped["Job"] = relationship(back_populates="skills")


class JobMatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-user match evaluation between a candidate profile and a job."""

    __tablename__ = "job_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_job_matches_user_job"),
        Index("ix_job_matches_user_score", "user_id", "overall_score"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidate_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    overall_score: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    match_class: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    skills_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    experience_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    education_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    title_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    location_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    semantic_similarity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    weights_used: Mapped[dict[str, float]] = mapped_column(JSONB, default=dict, nullable=False)
    matching_skills: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    missing_skills: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    relevant_projects: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    experience_fit: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    why_recommended: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    eligibility_concerns: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    scoring_mode: Mapped[str] = mapped_column(String(40), default="rule_based_only", nullable=False)
    scoring_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    profile_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    job_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    scored_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    job: Mapped["Job"] = relationship(back_populates="matches")
