"""Validation tests for the contract transport types.

The DTOs reject malformed values at construction time so that services and the UI
cannot accidentally propagate contradictory state.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from cerberus.contracts import (
    AlertFilter,
    AlertStatusChange,
    AuditEntry,
    ComponentHealth,
    DetectionFinding,
    EventBatch,
    EventCollectionQuery,
    FileScanFinding,
    IntegrityCheck,
    Page,
    PageRequest,
    ParseOutcome,
    ParserError,
    ProgressUpdate,
    QuarantineEligibility,
    QuarantineRequest,
    ReportArtifact,
    ReputationResult,
    RestoreRequest,
    ScanOptions,
    ScanReport,
    ScanTarget,
    utcnow,
)
from cerberus.domain import (
    AlertStatus,
    CollectionStatus,
    FileMetadata,
    FileVerdict,
    FindingProvenance,
    HealthStatus,
    LogEvent,
    ReportFormat,
    ReportSection,
    ReputationVerdict,
    ScanResult,
    ScanStatus,
    ScanType,
    Severity,
)

NOW = datetime(2026, 12, 7, 9, 30, tzinfo=UTC)
SHA = "d" * 64


def file_metadata(tmp_path: Path) -> FileMetadata:
    return FileMetadata(
        file_path=str(tmp_path / "sample.bin"),
        file_name="sample.bin",
        file_size=4,
        extension=".bin",
        scan_status=FileVerdict.CLEAN,
        sha256=SHA,
    )


def test_progress_update_bounds(tmp_path: Path) -> None:
    update = ProgressUpdate(
        files_discovered=10,
        files_processed=4,
        current_target=str(tmp_path / "a"),
        threats_detected=1,
        errors=0,
        fraction=0.4,
    )
    assert update.fraction == 0.4

    with pytest.raises(ValueError, match="non-negative"):
        ProgressUpdate(files_discovered=-1)
    with pytest.raises(ValueError, match="cannot exceed"):
        ProgressUpdate(files_discovered=1, files_processed=2)
    with pytest.raises(ValueError, match="fraction"):
        ProgressUpdate(fraction=1.5)


def test_component_health_validation() -> None:
    healthy = ComponentHealth(component="database", status=HealthStatus.HEALTHY)
    assert healthy.missing_permissions == ()

    with pytest.raises(ValueError, match="timezone-aware"):
        ComponentHealth(
            component="database",
            status=HealthStatus.HEALTHY,
            checked_at=datetime(2026, 12, 7),
        )
    with pytest.raises(TypeError, match="HealthStatus"):
        ComponentHealth(component="database", status="healthy")  # type: ignore[arg-type]


def test_page_and_page_request() -> None:
    request = PageRequest(offset=20, limit=10)
    assert request.limit == 10
    page = Page(items=("a", "b"), total=2, offset=0, limit=10)
    assert page.total == 2

    with pytest.raises(TypeError, match="integer"):
        PageRequest(offset="0")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="limit"):
        PageRequest(limit=1001)
    with pytest.raises(TypeError, match="tuple"):
        Page(items=[], total=0, offset=0, limit=1)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="total"):
        Page(items=(), total=-1, offset=0, limit=1)


def test_scan_target_and_options(tmp_path: Path) -> None:
    target = ScanTarget(path=str(tmp_path), kind=ScanType.FOLDER)
    options = ScanOptions(exclusions=("*.tmp",), max_file_size_bytes=1024)
    assert target.kind is ScanType.FOLDER
    assert options.exclusions == ("*.tmp",)

    with pytest.raises(ValueError, match="path"):
        ScanTarget(path="", kind=ScanType.FILE)
    with pytest.raises(TypeError, match="ScanType"):
        ScanTarget(path=str(tmp_path), kind="file")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="recursive"):
        ScanOptions(recursive=1)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="exclusions"):
        ScanOptions(exclusions=["*.tmp"])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="exclusion"):
        ScanOptions(exclusions=("",))
    with pytest.raises(ValueError, match="max_file_size_bytes"):
        ScanOptions(max_file_size_bytes=-1)


def test_scan_report_type_checks(tmp_path: Path) -> None:
    result = ScanResult(
        target_path=str(tmp_path),
        scan_type=ScanType.FOLDER,
        started_at=NOW,
        status=ScanStatus.COMPLETED,
    )
    finding = FileScanFinding(metadata=file_metadata(tmp_path), verdict=FileVerdict.CLEAN)
    report = ScanReport(result=result, findings=(finding,))
    assert report.findings[0].verdict is FileVerdict.CLEAN

    with pytest.raises(TypeError, match="ScanResult"):
        ScanReport(result="x")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="findings"):
        ScanReport(result=result, findings=[finding])  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="FileScanFinding"):
        ScanReport(result=result, findings=("x",))  # type: ignore[arg-type]


def test_event_collection_query_and_batch() -> None:
    query = EventCollectionQuery(since=NOW, sources=("journald",), limit=10)
    assert query.limit == 10

    with pytest.raises(ValueError, match="until"):
        EventCollectionQuery(since=NOW, until=NOW - timedelta(seconds=1))
    with pytest.raises(ValueError, match="limit"):
        EventCollectionQuery(limit=0)
    with pytest.raises(TypeError, match="sources"):
        EventCollectionQuery(sources=["journald"])  # type: ignore[arg-type]

    event = LogEvent(
        timestamp=NOW,
        source="journald",
        category="authentication",
        event_type="login_failed",
        severity=Severity.LOW,
        message="failed",
    )
    batch = EventBatch(
        events=(event,),
        collected_at=NOW,
        source_platform="linux",
        collection_status=CollectionStatus.COMPLETE,
        next_cursor="next",
    )
    assert batch.events[0] is event

    with pytest.raises(TypeError, match="LogEvent"):
        EventBatch(
            events=("x",),  # type: ignore[arg-type]
            collected_at=NOW,
            source_platform="linux",
            collection_status=CollectionStatus.COMPLETE,
        )
    with pytest.raises(TypeError, match="CollectionStatus"):
        EventBatch(
            events=(),
            collected_at=NOW,
            source_platform="linux",
            collection_status="complete",  # type: ignore[arg-type]
        )


def test_parser_error_and_outcome_validation() -> None:
    with pytest.raises(ValueError, match="record_index"):
        ParserError(record_index=-1, message="bad")
    with pytest.raises(TypeError, match="raw_record"):
        ParserError(record_index=0, message="bad", raw_record=1)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="errors"):
        ParseOutcome(errors=["x"])  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="raw_preserved"):
        ParseOutcome(raw_preserved=1)  # type: ignore[arg-type]


def test_detection_finding_confidence_bounds() -> None:
    event_id = LogEvent(
        timestamp=NOW,
        source="journald",
        category="auth",
        event_type="login_failed",
        severity=Severity.LOW,
        message="failed",
    ).id
    with pytest.raises(ValueError, match="confidence"):
        DetectionFinding(
            rule_id="r",
            rule_name="rule",
            matched_event_ids=(event_id,),
            detected_at=NOW,
            severity=Severity.LOW,
            evidence={},
            explanation="x",
            provenance=FindingProvenance.INCONCLUSIVE,
            confidence=1.1,
        )


def test_alert_filter_and_status_change() -> None:
    change = AlertStatusChange(
        alert_id="alert-1",
        from_status=AlertStatus.NEW,
        to_status=AlertStatus.UNDER_INVESTIGATION,
        changed_at=NOW,
        changed_by="local-user",
    )
    assert change.to_status is AlertStatus.UNDER_INVESTIGATION

    with pytest.raises(TypeError, match="tuple"):
        AlertFilter(severities=[Severity.HIGH])  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="from_status"):
        AlertStatusChange(
            alert_id="a",
            from_status="new",  # type: ignore[arg-type]
            to_status=AlertStatus.NEW,
            changed_at=NOW,
            changed_by="local-user",
        )
    with pytest.raises(TypeError, match="to_status"):
        AlertStatusChange(
            alert_id="a",
            from_status=None,
            to_status="new",  # type: ignore[arg-type]
            changed_at=NOW,
            changed_by="local-user",
        )


def test_audit_entry_validation() -> None:
    entry = AuditEntry(
        entity_type="alert",
        entity_id="a",
        action="status_change",
        recorded_at=NOW,
        actor="local-user",
        detail={"to": "resolved"},
    )
    assert entry.detail["to"] == "resolved"

    with pytest.raises(TypeError, match="detail"):
        AuditEntry(
            entity_type="alert",
            entity_id="a",
            action="x",
            recorded_at=NOW,
            actor="local-user",
            detail=[],  # type: ignore[arg-type]
        )


def test_quarantine_requests_and_integrity(tmp_path: Path) -> None:
    metadata = file_metadata(tmp_path)
    request = QuarantineRequest(file=metadata, confirmed=True)
    assert request.confirmed

    with pytest.raises(TypeError, match="confirmed"):
        QuarantineRequest(file=metadata, confirmed="yes")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="FileMetadata"):
        QuarantineRequest(file="x", confirmed=True)  # type: ignore[arg-type]

    restore = RestoreRequest(record_id="r", confirmed=True, destination_path=str(tmp_path))
    assert restore.overwrite is False
    with pytest.raises(TypeError, match="confirmed"):
        RestoreRequest(record_id="r", confirmed=1)  # type: ignore[arg-type]

    check = IntegrityCheck(
        record_id="r",
        expected_sha256=SHA,
        actual_sha256=SHA,
        matches=True,
    )
    assert check.matches
    with pytest.raises(TypeError, match="matches"):
        IntegrityCheck(
            record_id="r",
            expected_sha256=SHA,
            actual_sha256=SHA,
            matches="yes",  # type: ignore[arg-type]
        )


def test_report_artifact_validation(tmp_path: Path) -> None:
    artifact = ReportArtifact(
        path=str(tmp_path / "report.csv"),
        format=ReportFormat.CSV,
        sections=(ReportSection.ALERTS,),
        record_count=3,
    )
    assert artifact.record_count == 3

    with pytest.raises(ValueError, match="record_count"):
        ReportArtifact(
            path=str(tmp_path / "report.csv"),
            format=ReportFormat.CSV,
            sections=(ReportSection.ALERTS,),
            record_count=-1,
        )
    with pytest.raises(TypeError, match="ReportFormat"):
        ReportArtifact(
            path=str(tmp_path / "report.csv"),
            format="csv",  # type: ignore[arg-type]
            sections=(ReportSection.ALERTS,),
            record_count=1,
        )


def test_reputation_and_timestamp_helpers() -> None:
    result = ReputationResult(
        verdict=ReputationVerdict.UNKNOWN,
        provider="none",
        detail="disabled",
    )
    assert result.verdict is ReputationVerdict.UNKNOWN
    assert utcnow().tzinfo is not None

    with pytest.raises(TypeError, match="ReputationVerdict"):
        ReputationResult(verdict="clean", provider="x")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="provider"):
        ReputationResult(verdict=ReputationVerdict.CLEAN, provider="")


def test_quarantine_eligibility_requires_reason() -> None:
    assert QuarantineEligibility(eligible=True).reasons == ()
    with pytest.raises(TypeError, match="eligible"):
        QuarantineEligibility(eligible="yes")  # type: ignore[arg-type]
