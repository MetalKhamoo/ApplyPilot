"""Disabled connectors per RULES.md.

LinkedIn, Indeed, Glassdoor, and Wellfound have no public API / prohibit automation.
These connectors make ZERO network requests and always report unavailable.
"""

from __future__ import annotations

from app.services.connectors.base import BaseConnector, ConnectorStatus, NormalizedJob

DISABLED_REASON = "unavailable: no public API / terms prohibit automation"


class DisabledConnector(BaseConnector):
    allowed_hosts: set[str] = set()
    requires_board_slug = False

    def __init__(self, source_name: str, display_name: str) -> None:
        self.source_name = source_name
        self.display_name = display_name

    def get_status(self) -> ConnectorStatus:
        return ConnectorStatus(
            source_name=self.source_name,
            display_name=self.display_name,
            status="unavailable",
            reason=DISABLED_REASON,
            requires_board_slug=False,
        )

    def fetch_jobs(
        self,
        *,
        board_slug: str | None = None,
        company_name: str | None = None,
        query: str | None = None,
        location: str | None = None,
        max_results: int = 50,
    ) -> list[NormalizedJob]:
        # Intentionally makes zero network calls.
        return []


def disabled_connectors() -> list[DisabledConnector]:
    return [
        DisabledConnector("linkedin", "LinkedIn"),
        DisabledConnector("indeed", "Indeed"),
        DisabledConnector("glassdoor", "Glassdoor"),
        DisabledConnector("wellfound", "Wellfound"),
    ]
