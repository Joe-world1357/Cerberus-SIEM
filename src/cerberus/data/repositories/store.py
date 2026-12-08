"""Composition of concrete repositories exposed to the application layer.

``cerberus.application`` cannot import this module, so it depends on the structural
``Store`` protocol instead. This adapter is the only place that knows the concrete
SQLite repositories.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from ...contracts.results import OperationResult
from ...contracts.types import AlertFilter, Page, PageRequest
from ...domain.entities import (
    DetectionRule,
    FileMetadata,
    Investigation,
    LogEvent,
    QuarantineRecord,
    ScanResult,
    SecurityAlert,
)
from ...domain.enums import InvestigationStatus, QuarantineStatus, ScanStatus, Severity
from ..database import Database
from .alert import SqliteAlertRepository
from .audit import SqliteAuditRepository
from .event import SqliteEventRepository
from .file import SqliteFileMetadataRepository
from .investigation import SqliteInvestigationRepository
from .quarantine import SqliteQuarantineRepository
from .rule import SqliteRuleRepository
from .scan import SqliteScanRepository
from .settings import SqliteSettingsRepository


class SqliteStore:
    """Bundle of repositories plus the cross-entity queries the UI needs."""

    def __init__(self, database: Database) -> None:
        self.database = database
        self.alerts = SqliteAlertRepository(database)
        self.events = SqliteEventRepository(database)
        self.scans = SqliteScanRepository(database)
        self.files = SqliteFileMetadataRepository(database)
        self.rules = SqliteRuleRepository(database)
        self.investigations = SqliteInvestigationRepository(database)
        self.quarantine = SqliteQuarantineRepository(database)
        self.audit = SqliteAuditRepository(database)
        self.settings = SqliteSettingsRepository(database)

    # --------------------------------------------------------------- dashboard

    def count_alerts(self) -> OperationResult[int]:
        return self.alerts.count()

    def count_events(self) -> OperationResult[int]:
        return self.events.count()

    def count_scans(self) -> OperationResult[int]:
        return self.scans.count()

    def count_quarantine(self) -> OperationResult[int]:
        return self.quarantine.count()

    def count_rules(self) -> OperationResult[int]:
        return self.rules.count()

    def alert_severity_counts(self) -> OperationResult[dict[str, int]]:
        return self.alerts.severity_counts()

    def alert_detection_sources(self) -> OperationResult[tuple[str, ...]]:
        return self.alerts.detection_sources()

    def event_severity_counts(self) -> OperationResult[dict[str, int]]:
        return self.events.severity_counts()

    def event_sources(self) -> OperationResult[tuple[str, ...]]:
        return self.events.sources()

    def count_events_since(self, since: datetime) -> OperationResult[int]:
        return self.events.count_since(since)

    def count_events_before(self, before: datetime) -> OperationResult[int]:
        return self.events.count_before(before)

    # ------------------------------------------------------------------ pages

    def search_alerts(
        self, filters: AlertFilter, page: PageRequest
    ) -> OperationResult[Page[SecurityAlert]]:
        return self.alerts.search(filters, page)

    def search_events(
        self,
        *,
        text: str | None,
        severities: Sequence[Severity],
        sources: Sequence[str],
        page: PageRequest,
    ) -> OperationResult[Page[LogEvent]]:
        return self.events.search(
            text=text, severities=severities, sources=sources, page=page
        )

    def search_scans(
        self, statuses: Sequence[ScanStatus], page: PageRequest
    ) -> OperationResult[Page[ScanResult]]:
        return self.scans.search(statuses, page)

    def search_investigations(
        self, statuses: Sequence[InvestigationStatus], page: PageRequest
    ) -> OperationResult[Page[Investigation]]:
        return self.investigations.search(statuses, page)

    def search_quarantine(
        self, statuses: Sequence[QuarantineStatus], page: PageRequest
    ) -> OperationResult[Page[QuarantineRecord]]:
        return self.quarantine.search(statuses, page)

    def investigation_alerts(
        self, investigation_id: str
    ) -> OperationResult[tuple[SecurityAlert, ...]]:
        return self.investigations.alerts_for(investigation_id)

    def investigation_events(
        self, investigation_id: str
    ) -> OperationResult[tuple[LogEvent, ...]]:
        return self.investigations.events_for(investigation_id)

    def alert_events(self, alert_id: str) -> OperationResult[tuple[LogEvent, ...]]:
        return self.alerts.events_for(alert_id)

    # -------------------------------------------------------------- retention

    def purge_events_before(self, before: datetime) -> OperationResult[int]:
        return self.events.purge_before(before)

    # ---------------------------------------------------------- scan persistence

    def add_scan(self, scan: ScanResult) -> OperationResult[ScanResult]:
        return self.scans.add(scan)

    def update_scan(self, scan: ScanResult) -> OperationResult[ScanResult]:
        return self.scans.update(scan)

    def add_file(self, item: FileMetadata) -> OperationResult[FileMetadata]:
        return self.files.add(item)

    def files_for_scan(self, scan_id: str) -> OperationResult[tuple[FileMetadata, ...]]:
        return self.files.for_scan(scan_id)

    # ------------------------------------------------------------------- seed

    def add_rule(self, rule: DetectionRule) -> OperationResult[DetectionRule]:
        return self.rules.add(rule)

    def add_event(self, event: LogEvent) -> OperationResult[LogEvent]:
        return self.events.add(event)

    def add_alert(self, alert: SecurityAlert) -> OperationResult[SecurityAlert]:
        return self.alerts.add(alert)

    def add_investigation(
        self, investigation: Investigation
    ) -> OperationResult[Investigation]:
        return self.investigations.add(investigation)

    def add_quarantine(
        self, record: QuarantineRecord
    ) -> OperationResult[QuarantineRecord]:
        return self.quarantine.add(record)

    def add_audit_entry(self, entry: Any) -> OperationResult[Any]:
        return self.audit.record(entry)
