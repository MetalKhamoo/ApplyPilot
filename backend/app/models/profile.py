from typing import Any, Optional
import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CandidateProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured candidate profile, verified against uploaded resumes."""

    __tablename__ = "candidate_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    headline: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    degree: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    institution: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    graduation_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    gpa: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    target_titles: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    preferred_locations: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    work_modes: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    experience_level: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    years_of_experience: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    education: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    experience: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    projects: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    internships: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    achievements: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    certifications: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    links: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    work_authorization: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notice_period: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    salary_expectation: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    matching_weights: Mapped[dict[str, float]] = mapped_column(
        JSONB,
        default=lambda: {
            "skills": 35.0,
            "experience": 25.0,
            "education": 15.0,
            "title": 15.0,
            "location": 10.0,
        },
        nullable=False,
    )
    is_seeded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    embedding: Mapped[Optional[list[float]]] = mapped_column(JSONB, nullable=True)
    embedding_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    embedding_model: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    user: Mapped["User"] = relationship(back_populates="profile")
    skills: Mapped[list["Skill"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
    )
    resumes: Mapped[list["Resume"]] = relationship(back_populates="profile")


class Skill(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual candidate skill with verification status."""

    __tablename__ = "skills"
    __table_args__ = (
        UniqueConstraint("profile_id", "normalized_name", name="uq_skills_profile_normalized_name"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidate_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    proficiency: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    years_used: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    verified_from_resume: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="seed", nullable=False)

    profile: Mapped["CandidateProfile"] = relationship(back_populates="skills")


class Resume(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Uploaded base resume file and extracted text/structure."""

    __tablename__ = "resumes"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidate_profiles.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sha256_hash: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parsed_data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    profile: Mapped[Optional["CandidateProfile"]] = relationship(back_populates="resumes")
    versions: Mapped[list["ResumeVersion"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
    )


class ResumeVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tailored resume version linked to a base resume and optional target job."""

    __tablename__ = "resume_versions"
    __table_args__ = (
        Index("ix_resume_versions_resume_version", "resume_id", "version_number"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content_markdown: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    structured_content: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    diff_from_base: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    untraceable_flags: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    file_path_pdf: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    file_path_docx: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    resume: Mapped["Resume"] = relationship(back_populates="versions")
