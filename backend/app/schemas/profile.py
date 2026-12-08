from datetime import datetime
from typing import Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

Str255 = Field(default="", max_length=255)


class EducationItem(BaseModel):
    degree: str = Field(default="", max_length=255)
    institution: str = Field(default="", max_length=255)
    start_year: Optional[int] = Field(default=None, ge=1950, le=2100)
    end_year: Optional[int] = Field(default=None, ge=1950, le=2100)
    gpa: str = Field(default="", max_length=50)


class ExperienceItem(BaseModel):
    title: str = Field(default="", max_length=255)
    company: str = Field(default="", max_length=255)
    location: str = Field(default="", max_length=255)
    start_date: str = Field(default="", max_length=50)
    end_date: str = Field(default="", max_length=50)
    description: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("description")
    @classmethod
    def _cap_lines(cls, value: list[str]) -> list[str]:
        return [line[:1000] for line in value]


class ProjectItem(BaseModel):
    name: str = Field(default="", max_length=255)
    description: str = Field(default="", max_length=2000)
    technologies: list[str] = Field(default_factory=list, max_length=30)
    url: str = Field(default="", max_length=500)

    @field_validator("technologies")
    @classmethod
    def _cap_techs(cls, value: list[str]) -> list[str]:
        return [t[:80] for t in value]


class CertificationItem(BaseModel):
    name: str = Field(default="", max_length=255)
    issuer: str = Field(default="", max_length=255)
    year: str = Field(default="", max_length=20)


class SkillItem(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    verified: bool
    source: str


class ResumeOut(BaseModel):
    id: uuid.UUID
    filename: str
    mime_type: Optional[str]
    size_bytes: Optional[int]
    uploaded_at: datetime


class LlmStatus(BaseModel):
    configured: bool
    message: str


class ProfileOut(BaseModel):
    full_name: str
    email: str
    phone: str
    headline: str
    summary: str
    education: list[EducationItem]
    skills: list[SkillOut]
    projects: list[ProjectItem]
    experience: list[ExperienceItem]
    internships: list[ExperienceItem]
    certifications: list[CertificationItem]
    achievements: list[str]
    target_titles: list[str]
    preferred_locations: list[str]
    experience_level: str
    links: dict[str, str]
    resume: Optional[ResumeOut]
    llm: LlmStatus
    is_seeded: bool


def _clean_str_list(value: list[str], max_items: int, max_len: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in value:
        item = item.strip()[:max_len]
        if item and item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out[:max_items]


class ProfileUpdate(BaseModel):
    """Full editable profile. Omitted fields are left unchanged. `verified` is never client-settable."""

    full_name: Optional[str] = Field(default=None, max_length=255)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=50)
    headline: Optional[str] = Field(default=None, max_length=255)
    summary: Optional[str] = Field(default=None, max_length=2000)
    education: Optional[list[EducationItem]] = Field(default=None, max_length=20)
    skills: Optional[list[SkillItem]] = Field(default=None, max_length=150)
    projects: Optional[list[ProjectItem]] = Field(default=None, max_length=30)
    experience: Optional[list[ExperienceItem]] = Field(default=None, max_length=30)
    internships: Optional[list[ExperienceItem]] = Field(default=None, max_length=30)
    certifications: Optional[list[CertificationItem]] = Field(default=None, max_length=30)
    achievements: Optional[list[str]] = Field(default=None, max_length=30)
    target_titles: Optional[list[str]] = Field(default=None, max_length=40)
    preferred_locations: Optional[list[str]] = Field(default=None, max_length=40)
    experience_level: Optional[str] = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def _email_shape(cls, value: Optional[str]) -> Optional[str]:
        if value and "@" not in value:
            raise ValueError("Email must contain '@'")
        return value

    @field_validator("achievements")
    @classmethod
    def _achievements(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        return None if value is None else _clean_str_list(value, 30, 500)

    @field_validator("target_titles", "preferred_locations")
    @classmethod
    def _short_lists(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        return None if value is None else _clean_str_list(value, 40, 120)


class ResumeUploadResponse(BaseModel):
    profile: ProfileOut
    applied_fields: list[str]
    verified_skills: list[str]
    extracted_counts: dict[str, int]
    llm_status: str
