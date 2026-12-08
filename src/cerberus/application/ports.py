"""Structural boundaries between the application layer and persistence (FR-P2-004).

The application layer must not import ``cerberus.data``; these protocols describe the
operations it needs. :class:`cerberus.data.repositories.store.SqliteStore` satisfies them.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Protocol

from ..contracts.results import OperationResult
from ..contracts.types import AlertFilter, Page, PageRequest
from ..domain.entities import (
    FileMetadata,
    Investigation,
    LogEvent,
    QuarantineRecord,
    ScanResult,
    SecurityAlert,
)
from ..domain.enums import InvestigationStatus, QuarantineStatus, ScanStatus, Severity


class Store(Protocol):
    def count_alerts(self) -> OperationResult[int]: ...

    def count_events(self) -> OperationResult[int]: ...

    def count_scans(self) -> OperationResult[int]: ...

    def count_quarantine(self) -> OperationResult[int]: ...

    def count_rules(self) -> OperationResult[int]: ...

    def alert_severity_counts(self) -> OperationResult[dict[str, int]]: ...

    def alert_detection_sources(self) -> OperationResult[tuple[str, ...]]: ...

    def event_severity_counts(self) -> OperationResult[dict[str, int]]: ...

    def event_sources(self) -> OperationResult[tuple[str, ...]]: ...

    def count_events_since(self, since: datetime) -> OperationResult[int]: ...

    def count_events_before(self, before: datetime) -> OperationResult[int]: ...

    def search_alerts(
        self, filters: AlertFilter, page: PageRequest
    ) -> OperationResult[Page[SecurityAlert]]: ...

    def search_events(
        self,
        *,
        text: str | None,
        severities: Sequence[Severity],
        sources: Sequence[str],
        page: PageRequest,
    ) -> OperationResult[Page[LogEvent]]: ...

    def search_scans(
        self, statuses: Sequence[ScanStatus], page: PageRequest
    ) -> OperationResult[Page[ScanResult]]: ...

    def search_investigations(
        self, statuses: Sequence[InvestigationStatus], page: PageRequest
    ) -> OperationResult[Page[Investigation]]: ...

    def search_quarantine(
        self, statuses: Sequence[QuarantineStatus], page: PageRequest
    ) -> OperationResult[Page[QuarantineRecord]]: ...

    def investigation_alerts(
        self, investigation_id: str
    ) -> OperationResult[tuple[SecurityAlert, ...]]: ...

    def investigation_events(
        self, investigation_id: str
    ) -> OperationResult[tuple[LogEvent, ...]]: ...

    def alert_events(self, alert_id: str) -> OperationResult[tuple[LogEvent, ...]]: ...

    def purge_events_before(self, before: datetime) -> OperationResult[int]: ...

    # ---------------------------------------------------------- scan persistence

    def add_scan(self, scan: ScanResult) -> OperationResult[ScanResult]: ...

    def update_scan(self, scan: ScanResult) -> OperationResult[ScanResult]: ...

    def add_file(self, item: FileMetadata) -> OperationResult[FileMetadata]: ...

    def files_for_scan(self, scan_id: str) -> OperationResult[tuple[FileMetadata, ...]]: ...


class SettingsStore(Protocol):
    def get(self, key: str) -> OperationResult[Any | None]: ...

    def set(self, key: str, value: Any) -> OperationResult[None]: ...

    def delete(self, key: str) -> OperationResult[None]: ...

    def all(self) -> OperationResult[dict[str, Any]]: ...
