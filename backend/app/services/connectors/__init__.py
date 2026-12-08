from app.services.connectors.adzuna import AdzunaConnector
from app.services.connectors.ashby import AshbyConnector
from app.services.connectors.base import BaseConnector, ConnectorStatus, NormalizedJob
from app.services.connectors.disabled import DISABLED_REASON, DisabledConnector, disabled_connectors
from app.services.connectors.greenhouse import GreenhouseConnector
from app.services.connectors.lever import LeverConnector

WATCHLIST_SOURCES = {"greenhouse", "lever", "ashby"}


def all_connectors() -> dict[str, BaseConnector]:
    items: list[BaseConnector] = [
        GreenhouseConnector(),
        LeverConnector(),
        AshbyConnector(),
        AdzunaConnector(),
        *disabled_connectors(),
    ]
    return {c.source_name: c for c in items}


__all__ = [
    "BaseConnector",
    "ConnectorStatus",
    "NormalizedJob",
    "GreenhouseConnector",
    "LeverConnector",
    "AshbyConnector",
    "AdzunaConnector",
    "DisabledConnector",
    "DISABLED_REASON",
    "WATCHLIST_SOURCES",
    "all_connectors",
]
