"""Presentation helpers shared by repository-backed pages (Phase 2)."""

from __future__ import annotations

from datetime import datetime

from ..domain.enums import (
    AlertStatus,
    InvestigationStatus,
    QuarantineStatus,
    ScanStatus,
    Severity,
)

_SEVERITY_LABELS = {
    Severity.CRITICAL: "Critical",
    Severity.HIGH: "High",
    Severity.MEDIUM: "Medium",
    Severity.LOW: "Low",
    Severity.INFO: "Info",
}

_STATUS_LABELS = {
    AlertStatus.NEW: "New",
    AlertStatus.UNDER_INVESTIGATION: "Under investigation",
    AlertStatus.RESOLVED: "Resolved",
    AlertStatus.FALSE_POSITIVE: "False positive",
}

_INVESTIGATION_LABELS = {
    InvestigationStatus.OPEN: "Open",
    InvestigationStatus.IN_PROGRESS: "In progress",
    InvestigationStatus.CLOSED: "Closed",
}

_SCAN_LABELS = {
    ScanStatus.PENDING: "Pending",
    ScanStatus.RUNNING: "Running",
    ScanStatus.COMPLETED: "Completed",
    ScanStatus.FAILED: "Failed",
    ScanStatus.CANCELLED: "Cancelled",
}

_QUARANTINE_LABELS = {
    QuarantineStatus.QUARANTINED: "Quarantined",
    QuarantineStatus.RESTORED: "Restored",
    QuarantineStatus.RESTORE_FAILED: "Restore failed",
    QuarantineStatus.QUARANTINE_FAILED: "Quarantine failed",
}

SEVERITY_OPTIONS = (
    "All",
    "Critical",
    "High",
    "Medium",
    "Low",
    "Info",
)


def format_timestamp(value: datetime | None) -> str:
    """Render an aware timestamp as ``YYYY-MM-DD HH:MM:SS`` in local time."""
    if value is None:
        return "\u2014"
    return value.astimezone().strftime("%Y-%m-%d %H:%M:%S")


def format_short_timestamp(value: datetime | None) -> str:
    if value is None:
        return "\u2014"
    return value.astimezone().strftime("%Y-%m-%d %H:%M")


def severity_label(severity: Severity) -> str:
    return _SEVERITY_LABELS[severity]


def alert_status_label(status: AlertStatus) -> str:
    return _STATUS_LABELS[status]


def investigation_status_label(status: InvestigationStatus) -> str:
    return _INVESTIGATION_LABELS[status]


def scan_status_label(status: ScanStatus) -> str:
    return _SCAN_LABELS[status]


def quarantine_status_label(status: QuarantineStatus) -> str:
    return _QUARANTINE_LABELS[status]


def parse_severity(text: str) -> Severity | None:
    normalized = text.strip().lower()
    for severity in Severity:
        if severity.value == normalized or _SEVERITY_LABELS[severity].lower() == normalized:
            return severity
    return None


def parse_alert_status(text: str) -> AlertStatus | None:
    normalized = text.strip().lower()
    for status in AlertStatus:
        if status.value == normalized or _STATUS_LABELS[status].lower() == normalized:
            return status
    return None
