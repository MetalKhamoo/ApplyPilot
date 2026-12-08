"""Common connector interface and normalized job record."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

ConnectorStatusKind = Literal["active", "not_configured", "unavailable"]


@dataclass(frozen=True)
class ConnectorStatus:
    source_name: str
    display_name: str
    status: ConnectorStatusKind
    reason: str
    requires_board_slug: bool = False


@dataclass
class NormalizedJob:
    source: str
    source_job_id: str
    title: str
    company_name: str
    application_url: str
    description: str
    location: str | None = None
    work_mode: str | None = None  # "remote" | "hybrid" | "onsite" | None
    employment_type: str | None = None
    salary_stipend: str | None = None
    date_posted: datetime | None = None
    deadline: datetime | None = None
    raw_payload: dict[str, Any] = field(default_factory=dict)


def parse_iso_datetime(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def normalize_work_mode(value: str | None) -> str | None:
    if not value:
        return None
    low = value.strip().lower()
    if "remote" in low:
        return "remote"
    if "hybrid" in low:
        return "hybrid"
    if "on-site" in low or "onsite" in low or "in-office" in low or "in person" in low:
        return "onsite"
    return None


class BaseConnector(ABC):
    """Abstract base class for every ApplyPilot job source connector."""

    source_name: str
    display_name: str
    allowed_hosts: set[str]
    requires_board_slug: bool = False

    @abstractmethod
    def get_status(self) -> ConnectorStatus:
        """Report whether this connector is active, not_configured, or unavailable."""

    @abstractmethod
    def fetch_jobs(
        self,
        *,
        board_slug: str | None = None,
        company_name: str | None = None,
        query: str | None = None,
        location: str | None = None,
        max_results: int = 50,
    ) -> list[NormalizedJob]:
        """Fetch and return normalized jobs. Fields absent from the source stay None/empty."""
