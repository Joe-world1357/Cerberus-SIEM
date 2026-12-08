"""Stable domain enumerations.

These string values are persisted in SQLite and appear in exported reports. Renaming
a value requires a data migration, so treat them as an external contract.

The classifications mirror the SRS exactly:
- FR-P3-006 file verdicts
- FR-P5-005 detection provenance
- FR-P6-005 alert statuses
"""

from __future__ import annotations

from enum import StrEnum


class Severity(StrEnum):
    """Ordered severity scale used by alerts, findings, and rules.

    The SRS names severities but does not fix the scale. Phase 0 selects these five
    levels; UI ordering is CRITICAL > HIGH > MEDIUM > LOW > INFO.
    """

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ScanType(StrEnum):
    FILE = "file"
    FOLDER = "folder"


class ScanStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class FileVerdict(StrEnum):
    """Per-file result classification required by FR-P3-006.

    ``SKIPPED`` covers both explicitly excluded files and formats the approved engine
    does not support; the concrete reason is carried in ``error_detail``/``error``.
    """

    KNOWN_MALICIOUS = "known_malicious"
    SUSPICIOUS = "suspicious"
    CLEAN = "clean"
    INCONCLUSIVE = "inconclusive"
    SCAN_ERROR = "scan_error"
    SKIPPED = "skipped"


class FindingProvenance(StrEnum):
    """Detection provenance required by FR-P5-005.

    These categories must never be conflated. In particular, a collection failure is
    not a detection, and an inconclusive result is not evidence of malice.
    """

    KNOWN_MALICIOUS_MATCH = "known_malicious_match"
    HEURISTIC_DETECTION = "heuristic_detection"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    COLLECTION_ERROR = "collection_error"
    INCONCLUSIVE = "inconclusive"


class AlertStatus(StrEnum):
    NEW = "new"
    UNDER_INVESTIGATION = "under_investigation"
    RESOLVED = "resolved"
    FALSE_POSITIVE = "false_positive"


class InvestigationStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


class QuarantineStatus(StrEnum):
    QUARANTINED = "quarantined"
    RESTORED = "restored"
    RESTORE_FAILED = "restore_failed"
    QUARANTINE_FAILED = "quarantine_failed"


class HealthStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


class CollectionStatus(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    FAILED = "failed"


class ReportFormat(StrEnum):
    CSV = "csv"
    JSON = "json"


class ReportSection(StrEnum):
    SCANS = "scans"
    ALERTS = "alerts"
    EVENTS = "events"
    INVESTIGATIONS = "investigations"
    QUARANTINE = "quarantine"


class ReputationVerdict(StrEnum):
    UNKNOWN = "unknown"
    CLEAN = "clean"
    SUSPICIOUS = "suspicious"
    MALICIOUS = "malicious"
