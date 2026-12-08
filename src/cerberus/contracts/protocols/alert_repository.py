"""IAlertRepository - persistence boundary for alerts and their evidence (Phase 6)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol, runtime_checkable

from ...domain.entities import LogEvent, SecurityAlert
from ...domain.enums import AlertStatus
from ..results import OperationResult
from ..types import AlertFilter, AlertStatusChange, Page, PageRequest


@runtime_checkable
class IAlertRepository(Protocol):
    def add(self, alert: SecurityAlert) -> OperationResult[SecurityAlert]:
        """Persist a new alert. Duplicate IDs are rejected, not overwritten."""
        ...

    def get(self, alert_id: str) -> OperationResult[SecurityAlert | None]:
        """Return an alert or ``None`` when it does not exist."""
        ...

    def update(self, alert: SecurityAlert) -> OperationResult[SecurityAlert]:
        """Update editable alert content while preserving status history."""
        ...

    def change_status(
        self,
        alert_id: str,
        new_status: AlertStatus,
        *,
        changed_at: datetime,
        changed_by: str = "local-user",
        note: str | None = None,
    ) -> OperationResult[SecurityAlert]:
        """Apply a status transition and append an audit record (FR-P6-005/010)."""
        ...

    def search(
        self,
        filters: AlertFilter,
        page: PageRequest,
    ) -> OperationResult[Page[SecurityAlert]]:
        """Return a filtered, ordered page of alerts (FR-P6-002/003)."""
        ...

    def link_events(
        self,
        alert_id: str,
        event_ids: Sequence[str],
    ) -> OperationResult[None]:
        """Attach supporting events; existing links are preserved idempotently."""
        ...

    def events_for(self, alert_id: str) -> OperationResult[tuple[LogEvent, ...]]:
        """Return the alert's supporting events ordered by event timestamp."""
        ...

    def status_history(self, alert_id: str) -> OperationResult[tuple[AlertStatusChange, ...]]:
        """Return recorded status transitions in chronological order."""
        ...
