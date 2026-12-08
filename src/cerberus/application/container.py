"""Immutable application context handed to the Qt presentation layer."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .config import ConfigService
from .retention import RetentionService
from .scanning import ScanService
from .services import CerberusService


@dataclass(frozen=True, slots=True)
class HealthSnapshot:
    db_path: str
    schema_version: str | None
    table_counts: dict[str, int] = field(default_factory=dict)
    ok: bool = True
    error: str | None = None

    @property
    def storage_label(self) -> str:
        if not self.ok:
            return "Unavailable"
        return "Local SQLite"


@dataclass(slots=True)
class ApplicationContext:
    services: CerberusService | None = None
    config: ConfigService | None = None
    health: HealthSnapshot | None = None
    retention: RetentionService | None = None
    scan_service: ScanService | None = None
    error: str | None = None

    @property
    def ready(self) -> bool:
        return self.services is not None and self.error is None

    def require_health(self) -> HealthSnapshot:
        if self.health is not None:
            return self.health
        return HealthSnapshot(db_path="unavailable", schema_version=None, ok=False)


class ContainerProtocol(Protocol):
    """What the UI entry point needs from the composition root."""

    context: ApplicationContext

    def close(self) -> None: ...
