"""Application services used by the UI (FR-P2-001..007).

Services combine repository results into read models. They contain no SQL and never
import ``cerberus.data``; the composition root injects a :class:`Store`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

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
from .ports import Store


@dataclass(frozen=True, slots=True)
class DashboardStats:
    alerts: int
    events: int
    scans: int
    quarantine: int
    rules: int
    alert_severities: dict[str, int]
    event_severities: dict[str, int]
    sources: tuple[str, ...]
    recent_alerts: tuple[SecurityAlert, ...]
    recent_events: tuple[LogEvent, ...]
    recent_scans: tuple[ScanResult, ...]


@dataclass(frozen=True, slots=True)
class EventStats:
    total: int
    today: int
    critical: int
    sources: tuple[str, ...]


class CerberusService:
    """Read model facade for the desktop pages."""

    def __init__(self, store: Store) -> None:
        self._store = store

    # ----------------------------------------------------------------- dashboard

    def dashboard(self) -> OperationResult[DashboardStats]:
        r_alerts = self._store.count_alerts()
        r_events = self._store.count_events()
        r_scans = self._store.count_scans()
        r_quarantine = self._store.count_quarantine()
        r_rules = self._store.count_rules()
        r_alert_severities = self._store.alert_severity_counts()
        r_event_severities = self._store.event_severity_counts()
        r_sources = self._store.event_sources()
        r_recent_alerts = self._store.search_alerts(AlertFilter(), PageRequest(limit=5))
        r_recent_events = self._store.search_events(
            text=None, severities=(), sources=(), page=PageRequest(limit=5)
        )
        r_recent_scans = self._store.search_scans((), PageRequest(limit=5))
        for result in (
            r_alerts,
            r_events,
            r_scans,
            r_quarantine,
            r_rules,
            r_alert_severities,
            r_event_severities,
            r_sources,
            r_recent_alerts,
            r_recent_events,
            r_recent_scans,
        ):
            if result.error is not None:
                return OperationResult.failure(
                    result.error.code, result.error.message, detail=result.error.detail
                )
        return OperationResult.success(
            DashboardStats(
                alerts=r_alerts.unwrap(),
                events=r_events.unwrap(),
                scans=r_scans.unwrap(),
                quarantine=r_quarantine.unwrap(),
                rules=r_rules.unwrap(),
                alert_severities=r_alert_severities.unwrap(),
                event_severities=r_event_severities.unwrap(),
                sources=r_sources.unwrap(),
                recent_alerts=r_recent_alerts.unwrap().items,
                recent_events=r_recent_events.unwrap().items,
                recent_scans=r_recent_scans.unwrap().items,
            )
        )

    def counts(self) -> OperationResult[dict[str, int]]:
        results = (
            ("alerts", self._store.count_alerts()),
            ("events", self._store.count_events()),
            ("scans", self._store.count_scans()),
            ("quarantine", self._store.count_quarantine()),
            ("rules", self._store.count_rules()),
        )
        values: dict[str, int] = {}
        for key, result in results:
            if result.error is not None:
                return OperationResult.failure(
                    result.error.code, result.error.message, detail=result.error.detail
                )
            values[key] = result.unwrap()
        return OperationResult.success(values)

    # -------------------------------------------------------------------- alerts

    def alerts(
        self, filters: AlertFilter, page: PageRequest
    ) -> OperationResult[Page[SecurityAlert]]:
        return self._store.search_alerts(filters, page)

    def alert_events(self, alert_id: str) -> OperationResult[tuple[LogEvent, ...]]:
        return self._store.alert_events(alert_id)

    def alert_sources(self) -> OperationResult[tuple[str, ...]]:
        return self._store.alert_detection_sources()

    # -------------------------------------------------------------------- events

    def events(
        self,
        *,
        text: str | None,
        severities: Sequence[Severity] = (),
        sources: Sequence[str] = (),
        page: PageRequest | None = None,
    ) -> OperationResult[Page[LogEvent]]:
        return self._store.search_events(
            text=text,
            severities=severities,
            sources=sources,
            page=page if page is not None else PageRequest(),
        )

    def event_stats(self) -> OperationResult[EventStats]:
        now = datetime.now(UTC)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        r_total = self._store.count_events()
        r_today = self._store.count_events_since(start)
        r_severities = self._store.event_severity_counts()
        r_sources = self._store.event_sources()
        for result in (r_total, r_today, r_severities, r_sources):
            if result.error is not None:
                return OperationResult.failure(
                    result.error.code, result.error.message, detail=result.error.detail
                )
        severities = r_severities.unwrap()
        return OperationResult.success(
            EventStats(
                total=r_total.unwrap(),
                today=r_today.unwrap(),
                critical=int(severities.get(Severity.CRITICAL.value, 0)),
                sources=r_sources.unwrap(),
            )
        )

    # --------------------------------------------------------------------- scans

    def scans(
        self,
        statuses: Sequence[ScanStatus] = (),
        page: PageRequest | None = None,
    ) -> OperationResult[Page[ScanResult]]:
        return self._store.search_scans(
            statuses, page if page is not None else PageRequest()
        )

    def scan_files(self, scan_id: str) -> OperationResult[tuple[FileMetadata, ...]]:
        return self._store.files_for_scan(scan_id)

    # ------------------------------------------------------------ investigations

    def investigations(
        self,
        statuses: Sequence[InvestigationStatus] = (),
        page: PageRequest | None = None,
    ) -> OperationResult[Page[Investigation]]:
        return self._store.search_investigations(
            statuses, page if page is not None else PageRequest()
        )

    def investigation_alerts(
        self, investigation_id: str
    ) -> OperationResult[tuple[SecurityAlert, ...]]:
        return self._store.investigation_alerts(investigation_id)

    def investigation_events(
        self, investigation_id: str
    ) -> OperationResult[tuple[LogEvent, ...]]:
        return self._store.investigation_events(investigation_id)

    # ---------------------------------------------------------------- quarantine

    def quarantine(
        self,
        statuses: Sequence[QuarantineStatus] = (),
        page: PageRequest | None = None,
    ) -> OperationResult[Page[QuarantineRecord]]:
        return self._store.search_quarantine(
            statuses, page if page is not None else PageRequest()
        )
