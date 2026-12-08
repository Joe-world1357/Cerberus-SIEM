"""Phase 0 entity contract tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from cerberus.domain import (
    AlertStatus,
    DetectionRule,
    FileMetadata,
    FileVerdict,
    FindingProvenance,
    Investigation,
    InvestigationStatus,
    LogEvent,
    QuarantineRecord,
    QuarantineStatus,
    ScanResult,
    ScanStatus,
    ScanType,
    SecurityAlert,
    Severity,
)

NOW = datetime(2026, 12, 7, 9, 30, tzinfo=UTC)
LATER = NOW + timedelta(minutes=5)
SHA = "a" * 64


def make_event(**overrides: object) -> LogEvent:
    values: dict[str, object] = {
        "timestamp": NOW,
        "source": "journald",
        "category": "authentication",
        "event_type": "login_failed",
        "severity": Severity.MEDIUM,
        "message": "Failed password for root",
    }
    values.update(overrides)
    return LogEvent(**values)  # type: ignore[arg-type]


def make_alert(**overrides: object) -> SecurityAlert:
    values: dict[str, object] = {
        "title": "Repeated failed logins",
        "description": "Five failures in sixty seconds",
        "severity": Severity.HIGH,
        "detection_source": "threat-detection-engine",
        "detection_type": "brute_force",
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(overrides)
    return SecurityAlert(**values)  # type: ignore[arg-type]


def make_scan(**overrides: object) -> ScanResult:
    values: dict[str, object] = {
        "target_path": "/home/user/samples",
        "scan_type": ScanType.FOLDER,
        "started_at": NOW,
        "status": ScanStatus.RUNNING,
    }
    values.update(overrides)
    return ScanResult(**values)  # type: ignore[arg-type]


def make_file(**overrides: object) -> FileMetadata:
    values: dict[str, object] = {
        "file_path": "/home/user/samples/a.bin",
        "file_name": "a.bin",
        "file_size": 1024,
        "extension": ".bin",
        "scan_status": FileVerdict.CLEAN,
        "sha256": SHA,
    }
    values.update(overrides)
    return FileMetadata(**values)  # type: ignore[arg-type]


def test_log_event_defaults_are_independent() -> None:
    first = make_event()
    second = make_event()
    first.metadata["x"] = 1
    assert second.metadata == {}
    assert first.id != second.id
    UUID(first.id)


def test_log_event_rejects_invalid_fields() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        make_event(timestamp=datetime(2026, 12, 7, 9, 30))
    with pytest.raises(ValueError, match="source"):
        make_event(source="  ")
    with pytest.raises(TypeError, match="severity"):
        make_event(severity="high")


def test_security_alert_valid_and_ordering() -> None:
    alert = make_alert(related_event_ids=(make_event().id,))
    assert alert.status is AlertStatus.NEW
    assert alert.evidence == {}

    with pytest.raises(ValueError, match="updated_at"):
        make_alert(created_at=LATER, updated_at=NOW)
    with pytest.raises(TypeError, match="related_event_ids"):
        make_alert(related_event_ids=[make_event().id])


def test_scan_result_counters_and_times() -> None:
    result = make_scan(files_scanned=10, threats_detected=1, errors_count=2)
    assert result.completed_at is None

    with pytest.raises(ValueError, match="files_scanned"):
        make_scan(files_scanned=-1)
    with pytest.raises(ValueError, match="completed_at"):
        make_scan(completed_at=NOW - timedelta(seconds=1))
    with pytest.raises(TypeError, match="scan_type"):
        make_scan(scan_type="folder")


def test_file_metadata_hash_and_verdict_validation() -> None:
    file = make_file(scan_status=FileVerdict.SCAN_ERROR, error_detail="permission denied")
    assert file.sha256 == SHA

    with pytest.raises(ValueError, match="sha256"):
        make_file(sha256="not-a-hash")
    with pytest.raises(ValueError, match="sha256"):
        make_file(sha256="A" * 64)
    with pytest.raises(ValueError, match="file_size"):
        make_file(file_size=-5)
    with pytest.raises(TypeError, match="scan_status"):
        make_file(scan_status="clean")


def test_detection_rule_envelope() -> None:
    rule = DetectionRule(
        name="ssh-brute-force",
        description="Five failures in sixty seconds",
        rule_type="threshold",
        severity=Severity.HIGH,
        definition={"window_seconds": 60, "count": 5},
    )
    assert rule.enabled is True
    assert rule.version == 1

    with pytest.raises(ValueError, match="version"):
        DetectionRule(
            name="r",
            description="d",
            rule_type="threshold",
            severity=Severity.LOW,
            definition={},
            version=0,
        )
    with pytest.raises(TypeError, match="enabled"):
        DetectionRule(
            name="r",
            description="d",
            rule_type="threshold",
            severity=Severity.LOW,
            definition={},
            enabled=1,  # type: ignore[arg-type]
        )


def test_investigation_and_quarantine_records() -> None:
    investigation = Investigation(title="Lateral movement", description="")
    assert investigation.status is InvestigationStatus.OPEN

    record = QuarantineRecord(
        original_path="/home/user/samples/a.bin",
        stored_path="/home/user/.local/share/cerberus/quarantine/abc",
        sha256=SHA,
        quarantine_time=NOW,
        status=QuarantineStatus.QUARANTINED,
    )
    assert record.related_alert_id is None

    with pytest.raises(ValueError, match="sha256"):
        QuarantineRecord(
            original_path="/a",
            stored_path="/b",
            sha256="xyz",
            quarantine_time=NOW,
            status=QuarantineStatus.QUARANTINED,
        )


def test_classification_vocabulary_matches_srs() -> None:
    assert {item.value for item in FileVerdict} == {
        "known_malicious",
        "suspicious",
        "clean",
        "inconclusive",
        "scan_error",
        "skipped",
    }
    assert {item.value for item in FindingProvenance} == {
        "known_malicious_match",
        "heuristic_detection",
        "suspicious_activity",
        "collection_error",
        "inconclusive",
    }
    assert {item.value for item in AlertStatus} == {
        "new",
        "under_investigation",
        "resolved",
        "false_positive",
    }
