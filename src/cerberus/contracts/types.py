"""Transport types shared by the Cerberus component contracts.

These are plain immutable values. They contain no I/O, no UI dependency, and no
platform-specific behavior; every layer may import them through ``cerberus.contracts``.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from ..domain.entities import FileMetadata, LogEvent, ScanResult
from ..domain.enums import (
    AlertStatus,
    CollectionStatus,
    FileVerdict,
    FindingProvenance,
    HealthStatus,
    ReportFormat,
    ReportSection,
    ReputationVerdict,
    ScanType,
    Severity,
)
from .results import OperationCancelled


def utcnow() -> datetime:
    """Return the current timezone-aware UTC time."""
    return datetime.now(UTC)


def _require_text(value: str, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")


def _require_aware(value: datetime, name: str) -> None:
    if not isinstance(value, datetime):
        raise TypeError(f"{name} must be a datetime")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


def _optional_aware(value: datetime | None, name: str) -> None:
    if value is not None:
        _require_aware(value, name)


class CancellationToken:
    """Cooperative cancellation for scans, parsers, and collections.

    The token is thread-safe. Workers poll :attr:`is_cancelled` or call
    :meth:`check` at safe points; they remain responsible for leaving persisted state
    consistent when they abort.
    """

    __slots__ = ("_event",)

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def check(self) -> None:
        if self._event.is_set():
            raise OperationCancelled("operation cancelled")


@dataclass(frozen=True, slots=True)
class ProgressUpdate:
    """Progress emitted by long-running operations (FR-P3-007)."""

    files_discovered: int = 0
    files_processed: int = 0
    current_target: str | None = None
    threats_detected: int = 0
    errors: int = 0
    fraction: float | None = None

    def __post_init__(self) -> None:
        for name in ("files_discovered", "files_processed", "threats_detected", "errors"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        if self.files_processed > self.files_discovered:
            raise ValueError("files_processed cannot exceed files_discovered")
        if self.fraction is not None and not 0.0 <= self.fraction <= 1.0:
            raise ValueError("fraction must be between 0.0 and 1.0")


ProgressCallback = Callable[[ProgressUpdate], None]


@dataclass(frozen=True, slots=True)
class ComponentHealth:
    """Health snapshot surfaced by FR-P4-010 and FR-P8-005."""

    component: str
    status: HealthStatus
    checked_at: datetime = field(default_factory=utcnow)
    detail: str | None = None
    last_success_at: datetime | None = None
    missing_permissions: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_text(self.component, "component")
        if not isinstance(self.status, HealthStatus):
            raise TypeError("status must be a HealthStatus")
        _require_aware(self.checked_at, "checked_at")
        _optional_aware(self.last_success_at, "last_success_at")
        if not isinstance(self.missing_permissions, tuple):
            raise TypeError("missing_permissions must be a tuple")


@dataclass(frozen=True, slots=True)
class PageRequest:
    offset: int = 0
    limit: int = 100

    def __post_init__(self) -> None:
        if not isinstance(self.offset, int) or isinstance(self.offset, bool):
            raise TypeError("offset must be an integer")
        if not isinstance(self.limit, int) or isinstance(self.limit, bool):
            raise TypeError("limit must be an integer")
        if self.offset < 0:
            raise ValueError("offset must be >= 0")
        if not 1 <= self.limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")


@dataclass(frozen=True, slots=True)
class Page[T]:
    items: tuple[T, ...]
    total: int
    offset: int
    limit: int

    def __post_init__(self) -> None:
        if not isinstance(self.items, tuple):
            raise TypeError("items must be a tuple")
        if not isinstance(self.total, int) or isinstance(self.total, bool):
            raise TypeError("total must be an integer")
        if not isinstance(self.offset, int) or isinstance(self.offset, bool):
            raise TypeError("offset must be an integer")
        if not isinstance(self.limit, int) or isinstance(self.limit, bool):
            raise TypeError("limit must be an integer")
        if self.total < 0:
            raise ValueError("total must be >= 0")
        if self.offset < 0:
            raise ValueError("offset must be >= 0")
        if self.limit < 1:
            raise ValueError("limit must be >= 1")


# ---------------------------------------------------------------------------
# File scanning (Phase 3)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ScanTarget:
    path: str
    kind: ScanType

    def __post_init__(self) -> None:
        _require_text(self.path, "path")
        if not isinstance(self.kind, ScanType):
            raise TypeError("kind must be a ScanType")


@dataclass(frozen=True, slots=True)
class ScanOptions:
    recursive: bool = True
    exclusions: tuple[str, ...] = ()
    follow_symlinks: bool = False
    max_file_size_bytes: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.recursive, bool):
            raise TypeError("recursive must be a bool")
        if not isinstance(self.follow_symlinks, bool):
            raise TypeError("follow_symlinks must be a bool")
        if not isinstance(self.exclusions, tuple):
            raise TypeError("exclusions must be a tuple")
        for pattern in self.exclusions:
            _require_text(pattern, "exclusion")
        if self.max_file_size_bytes is not None and self.max_file_size_bytes < 0:
            raise ValueError("max_file_size_bytes must be >= 0")


@dataclass(frozen=True, slots=True)
class FileScanFinding:
    """Per-file result. A scan error must never be reported as clean (FR-P3-006)."""

    metadata: FileMetadata
    verdict: FileVerdict
    detection_name: str | None = None
    detection_source: str | None = None
    error: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.metadata, FileMetadata):
            raise TypeError("metadata must be a FileMetadata")
        if not isinstance(self.verdict, FileVerdict):
            raise TypeError("verdict must be a FileVerdict")
        if self.verdict is FileVerdict.SCAN_ERROR and not self.error:
            raise ValueError("a scan_error verdict must carry an error description")
        if (
            self.verdict in (FileVerdict.KNOWN_MALICIOUS, FileVerdict.SUSPICIOUS)
            and not self.detection_source
        ):
            raise ValueError("malicious or suspicious verdicts require a detection source")


@dataclass(frozen=True, slots=True)
class EngineDetection:
    """Raw classification returned by the approved malware engine.

    The low-level engine adapter (ClamAV) populates this; the local scanner adds file
    metadata, hashing, traversal, and persistence. An engine error is never clean.
    """

    verdict: FileVerdict
    detection_name: str | None = None
    detection_source: str | None = None
    error: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.verdict, FileVerdict):
            raise TypeError("verdict must be a FileVerdict")
        if self.verdict is FileVerdict.SCAN_ERROR and not self.error:
            raise ValueError("a scan_error verdict must carry an error description")
        if (
            self.verdict in (FileVerdict.KNOWN_MALICIOUS, FileVerdict.SUSPICIOUS)
            and not self.detection_source
        ):
            raise ValueError("malicious or suspicious verdicts require a detection source")
        for name in ("detection_name", "detection_source", "error"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")


@dataclass(frozen=True, slots=True)
class ScanIssue:
    """A non-file problem encountered while traversing or scanning (FR-P3-010)."""

    path: str
    message: str

    def __post_init__(self) -> None:
        _require_text(self.path, "path")
        _require_text(self.message, "message")


@dataclass(frozen=True, slots=True)
class ScanReport:
    result: ScanResult
    findings: tuple[FileScanFinding, ...] = ()
    issues: tuple[ScanIssue, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.result, ScanResult):
            raise TypeError("result must be a ScanResult")
        if not isinstance(self.findings, tuple):
            raise TypeError("findings must be a tuple")
        for finding in self.findings:
            if not isinstance(finding, FileScanFinding):
                raise TypeError("findings must contain FileScanFinding values")
        if not isinstance(self.issues, tuple):
            raise TypeError("issues must be a tuple")
        for issue in self.issues:
            if not isinstance(issue, ScanIssue):
                raise TypeError("issues must contain ScanIssue values")


# ---------------------------------------------------------------------------
# Event collection and log parsing (Phase 4)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EventCollectionQuery:
    since: datetime | None = None
    until: datetime | None = None
    sources: tuple[str, ...] = ()
    cursor: str | None = None
    limit: int = 500

    def __post_init__(self) -> None:
        _optional_aware(self.since, "since")
        _optional_aware(self.until, "until")
        if self.since is not None and self.until is not None and self.until < self.since:
            raise ValueError("until cannot precede since")
        if not isinstance(self.sources, tuple):
            raise TypeError("sources must be a tuple")
        if self.cursor is not None:
            _require_text(self.cursor, "cursor")
        if not 1 <= self.limit <= 10_000:
            raise ValueError("limit must be between 1 and 10000")


@dataclass(frozen=True, slots=True)
class EventBatch:
    events: tuple[LogEvent, ...]
    collected_at: datetime
    source_platform: str
    collection_status: CollectionStatus
    next_cursor: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.events, tuple):
            raise TypeError("events must be a tuple")
        for event in self.events:
            if not isinstance(event, LogEvent):
                raise TypeError("events must contain LogEvent values")
        _require_aware(self.collected_at, "collected_at")
        _require_text(self.source_platform, "source_platform")
        if not isinstance(self.collection_status, CollectionStatus):
            raise TypeError("collection_status must be a CollectionStatus")
        if self.next_cursor is not None:
            _require_text(self.next_cursor, "next_cursor")


@dataclass(frozen=True, slots=True)
class ParseRequest:
    """One imported log source. Exactly one of ``path`` or ``text`` is provided."""

    name: str
    format_id: str
    path: str | None = None
    text: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.name, "name")
        _require_text(self.format_id, "format_id")
        if (self.path is None) == (self.text is None):
            raise ValueError("exactly one of path or text must be provided")
        if self.path is not None:
            _require_text(self.path, "path")
        if self.text is not None and not isinstance(self.text, str):
            raise TypeError("text must be a string")


@dataclass(frozen=True, slots=True)
class ParserError:
    record_index: int
    message: str
    raw_record: str | None = None

    def __post_init__(self) -> None:
        if self.record_index < 0:
            raise ValueError("record_index must be >= 0")
        _require_text(self.message, "message")
        if self.raw_record is not None and not isinstance(self.raw_record, str):
            raise TypeError("raw_record must be a string or None")


@dataclass(frozen=True, slots=True)
class ParseOutcome:
    events: tuple[LogEvent, ...] = ()
    total_records: int = 0
    parsed_records: int = 0
    rejected_records: int = 0
    skipped_records: int = 0
    errors: tuple[ParserError, ...] = ()
    raw_preserved: bool = False

    def __post_init__(self) -> None:
        counts = {
            "total_records": self.total_records,
            "parsed_records": self.parsed_records,
            "rejected_records": self.rejected_records,
            "skipped_records": self.skipped_records,
        }
        for name, value in counts.items():
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        if self.parsed_records + self.rejected_records + self.skipped_records > self.total_records:
            raise ValueError("parsed + rejected + skipped cannot exceed total_records")
        if not isinstance(self.events, tuple):
            raise TypeError("events must be a tuple")
        if not isinstance(self.errors, tuple):
            raise TypeError("errors must be a tuple")
        if not isinstance(self.raw_preserved, bool):
            raise TypeError("raw_preserved must be a bool")


# ---------------------------------------------------------------------------
# Detection (Phase 5)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DetectionFinding:
    """A reproducible detection result with provenance and evidence (FR-P5-004/005)."""

    rule_id: str
    rule_name: str
    matched_event_ids: tuple[str, ...]
    detected_at: datetime
    severity: Severity
    evidence: dict[str, Any]
    explanation: str
    provenance: FindingProvenance
    confidence: float | None = None

    def __post_init__(self) -> None:
        _require_text(self.rule_id, "rule_id")
        _require_text(self.rule_name, "rule_name")
        if not isinstance(self.matched_event_ids, tuple) or not self.matched_event_ids:
            raise ValueError("matched_event_ids must be a non-empty tuple")
        _require_aware(self.detected_at, "detected_at")
        if not isinstance(self.severity, Severity):
            raise TypeError("severity must be a Severity")
        if not isinstance(self.evidence, dict):
            raise TypeError("evidence must be a dict")
        _require_text(self.explanation, "explanation")
        if not isinstance(self.provenance, FindingProvenance):
            raise TypeError("provenance must be a FindingProvenance")
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")


# ---------------------------------------------------------------------------
# Alerts and investigations (Phase 6)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AlertFilter:
    """Filters required by FR-P6-002/003. Empty tuples mean "no constraint"."""

    severities: tuple[Severity, ...] = ()
    statuses: tuple[AlertStatus, ...] = ()
    detection_sources: tuple[str, ...] = ()
    detection_types: tuple[str, ...] = ()
    event_categories: tuple[str, ...] = ()
    created_from: datetime | None = None
    created_to: datetime | None = None
    text: str | None = None

    def __post_init__(self) -> None:
        for name in ("severities", "statuses", "detection_sources", "detection_types", "event_categories"):
            if not isinstance(getattr(self, name), tuple):
                raise TypeError(f"{name} must be a tuple")
        _optional_aware(self.created_from, "created_from")
        _optional_aware(self.created_to, "created_to")
        if (
            self.created_from is not None
            and self.created_to is not None
            and self.created_to < self.created_from
        ):
            raise ValueError("created_to cannot precede created_from")
        if self.text is not None:
            _require_text(self.text, "text")


@dataclass(frozen=True, slots=True)
class AlertStatusChange:
    alert_id: str
    from_status: AlertStatus | None
    to_status: AlertStatus
    changed_at: datetime
    changed_by: str
    note: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.alert_id, "alert_id")
        if self.from_status is not None and not isinstance(self.from_status, AlertStatus):
            raise TypeError("from_status must be an AlertStatus or None")
        if not isinstance(self.to_status, AlertStatus):
            raise TypeError("to_status must be an AlertStatus")
        _require_aware(self.changed_at, "changed_at")
        _require_text(self.changed_by, "changed_by")


@dataclass(frozen=True, slots=True)
class AuditEntry:
    entity_type: str
    entity_id: str
    action: str
    recorded_at: datetime
    actor: str
    detail: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        for name in ("entity_type", "entity_id", "action", "actor"):
            _require_text(getattr(self, name), name)
        _require_aware(self.recorded_at, "recorded_at")
        if not isinstance(self.detail, dict):
            raise TypeError("detail must be a dict")


# ---------------------------------------------------------------------------
# Quarantine (Phase 7)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class QuarantineEligibility:
    eligible: bool
    reasons: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.eligible, bool):
            raise TypeError("eligible must be a bool")
        if not self.eligible and not self.reasons:
            raise ValueError("an ineligible result must explain why")


@dataclass(frozen=True, slots=True)
class QuarantineRequest:
    """A user-initiated quarantine request.

    ``confirmed`` records that the UI showed the target and proposed action and the
    user approved it (FR-P7-002). The manager still rejects unconfirmed requests; the
    flag is not a substitute for the manager's own validation.
    """

    file: FileMetadata
    confirmed: bool
    alert_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.file, FileMetadata):
            raise TypeError("file must be a FileMetadata")
        if not isinstance(self.confirmed, bool):
            raise TypeError("confirmed must be a bool")
        if self.alert_id is not None:
            _require_text(self.alert_id, "alert_id")


@dataclass(frozen=True, slots=True)
class RestoreRequest:
    record_id: str
    confirmed: bool
    destination_path: str | None = None
    overwrite: bool = False

    def __post_init__(self) -> None:
        _require_text(self.record_id, "record_id")
        if not isinstance(self.confirmed, bool):
            raise TypeError("confirmed must be a bool")
        if self.destination_path is not None:
            _require_text(self.destination_path, "destination_path")
        if not isinstance(self.overwrite, bool):
            raise TypeError("overwrite must be a bool")


@dataclass(frozen=True, slots=True)
class IntegrityCheck:
    record_id: str
    expected_sha256: str
    actual_sha256: str | None
    matches: bool
    checked_at: datetime = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        _require_text(self.record_id, "record_id")
        _require_text(self.expected_sha256, "expected_sha256")
        _require_aware(self.checked_at, "checked_at")
        if not isinstance(self.matches, bool):
            raise TypeError("matches must be a bool")


# ---------------------------------------------------------------------------
# Reporting (Phase 8) and optional reputation
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ReportSpec:
    format: ReportFormat
    sections: tuple[ReportSection, ...]
    destination_path: str
    filters: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.format, ReportFormat):
            raise TypeError("format must be a ReportFormat")
        if not self.sections:
            raise ValueError("at least one report section is required")
        for section in self.sections:
            if not isinstance(section, ReportSection):
                raise TypeError("sections must contain ReportSection values")
        _require_text(self.destination_path, "destination_path")
        if not isinstance(self.filters, dict):
            raise TypeError("filters must be a dict")


@dataclass(frozen=True, slots=True)
class ReportArtifact:
    path: str
    format: ReportFormat
    sections: tuple[ReportSection, ...]
    record_count: int
    generated_at: datetime = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        _require_text(self.path, "path")
        if not isinstance(self.format, ReportFormat):
            raise TypeError("format must be a ReportFormat")
        if self.record_count < 0:
            raise ValueError("record_count must be >= 0")
        _require_aware(self.generated_at, "generated_at")


@dataclass(frozen=True, slots=True)
class ReputationResult:
    verdict: ReputationVerdict
    provider: str
    checked_at: datetime = field(default_factory=utcnow)
    score: float | None = None
    detail: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.verdict, ReputationVerdict):
            raise TypeError("verdict must be a ReputationVerdict")
        _require_text(self.provider, "provider")
        _require_aware(self.checked_at, "checked_at")
        if self.score is not None and not 0.0 <= self.score <= 1.0:
            raise ValueError("score must be between 0.0 and 1.0")


__all__ = [
    "AlertFilter",
    "AlertStatusChange",
    "AuditEntry",
    "CancellationToken",
    "ComponentHealth",
    "DetectionFinding",
    "EngineDetection",
    "EventBatch",
    "EventCollectionQuery",
    "FileScanFinding",
    "IntegrityCheck",
    "Page",
    "PageRequest",
    "ParseOutcome",
    "ParseRequest",
    "ParserError",
    "ProgressCallback",
    "ProgressUpdate",
    "QuarantineEligibility",
    "QuarantineRequest",
    "ReportArtifact",
    "ReportSpec",
    "ReputationResult",
    "RestoreRequest",
    "ScanIssue",
    "ScanOptions",
    "ScanReport",
    "ScanTarget",
    "utcnow",
]
