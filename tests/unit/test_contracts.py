"""Contract and result-object tests.

The fakes below are test-only. They are not registered as application
implementations and are never used to present results to a user (GDR-002).
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from cerberus.contracts import (
    AlertFilter,
    CancellationToken,
    DetectionFinding,
    EventBatch,
    EventCollectionQuery,
    FileScanFinding,
    IAlertRepository,
    IDetectionEngine,
    IEventCollector,
    IFileScanner,
    ILogParser,
    IQuarantineManager,
    IReportGenerator,
    IReputationProvider,
    OperationCancelled,
    OperationError,
    OperationFailure,
    OperationResult,
    Page,
    PageRequest,
    ParseOutcome,
    ParseRequest,
    ParserError,
    QuarantineEligibility,
    QuarantineRequest,
    ReportArtifact,
    ReportSpec,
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
    DetectionRule,
    FileMetadata,
    FileVerdict,
    FindingProvenance,
    HealthStatus,
    LogEvent,
    QuarantineRecord,
    ReportFormat,
    ReportSection,
    ReputationVerdict,
    ScanResult,
    ScanStatus,
    SecurityAlert,
    Severity,
)

NOW = datetime(2026, 12, 7, 9, 30, tzinfo=UTC)
SHA = "b" * 64


def event() -> LogEvent:
    return LogEvent(
        timestamp=NOW,
        source="journald",
        category="authentication",
        event_type="login_failed",
        severity=Severity.MEDIUM,
        message="Failed password",
    )


class FakeScanner:
    def engine_name(self) -> str:
        return "fake-engine"

    def health(self) -> Any:
        return None

    def scan(
        self,
        target: ScanTarget,
        options: ScanOptions | None = None,
        *,
        progress: Any = None,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[ScanReport]:
        return OperationResult.success(
            ScanReport(
                result=ScanResult(
                    target_path=target.path,
                    scan_type=target.kind,
                    started_at=NOW,
                    status=ScanStatus.COMPLETED,
                )
            )
        )

    def inspect(self, file: FileMetadata) -> OperationResult[FileMetadata]:
        return OperationResult.success(file)


class FakeCollector:
    def collector_name(self) -> str:
        return "fake-collector"

    def health(self) -> Any:
        return None

    def collect(
        self,
        query: EventCollectionQuery,
        *,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[EventBatch]:
        return OperationResult.success(
            EventBatch(
                events=(),
                collected_at=NOW,
                source_platform="linux",
                collection_status=CollectionStatus.COMPLETE,
            )
        )


class FakeParser:
    def parser_id(self) -> str:
        return "fake-parser"

    def supported_formats(self) -> tuple[str, ...]:
        return ("jsonl",)

    def parse(
        self,
        request: ParseRequest,
        *,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[ParseOutcome]:
        return OperationResult.success(ParseOutcome())


class FakeDetectionEngine:
    def engine_name(self) -> str:
        return "fake-rules/1"

    def validate_rule(self, rule: DetectionRule) -> OperationResult[None]:
        return OperationResult.success()

    def evaluate(self, events: Any, rules: Any) -> OperationResult[tuple[DetectionFinding, ...]]:
        return OperationResult.success(())

    def test_rule(self, rule: DetectionRule, events: Any) -> OperationResult[tuple[DetectionFinding, ...]]:
        return OperationResult.success(())


class FakeAlertRepository:
    def add(self, alert: SecurityAlert) -> OperationResult[SecurityAlert]:
        return OperationResult.success(alert)

    def get(self, alert_id: str) -> OperationResult[SecurityAlert | None]:
        return OperationResult.success(None)

    def update(self, alert: SecurityAlert) -> OperationResult[SecurityAlert]:
        return OperationResult.success(alert)

    def change_status(self, alert_id: str, new_status: AlertStatus, **kwargs: Any) -> OperationResult[SecurityAlert]:
        return OperationResult.failure("not_implemented", "test double")

    def search(self, filters: AlertFilter, page: PageRequest) -> OperationResult[Page[SecurityAlert]]:
        return OperationResult.success(Page(items=(), total=0, offset=0, limit=page.limit))

    def link_events(self, alert_id: str, event_ids: Any) -> OperationResult[None]:
        return OperationResult.success()

    def events_for(self, alert_id: str) -> OperationResult[tuple[LogEvent, ...]]:
        return OperationResult.success(())

    def status_history(self, alert_id: str) -> OperationResult[tuple[Any, ...]]:
        return OperationResult.success(())


class FakeQuarantineManager:
    def assess(self, file: FileMetadata) -> OperationResult[QuarantineEligibility]:
        return OperationResult.success(QuarantineEligibility(eligible=True))

    def quarantine(self, request: QuarantineRequest) -> OperationResult[QuarantineRecord]:
        return OperationResult.failure("not_implemented", "test double")

    def restore(self, request: RestoreRequest) -> OperationResult[QuarantineRecord]:
        return OperationResult.failure("not_implemented", "test double")

    def verify(self, record_id: str) -> OperationResult[Any]:
        return OperationResult.failure("not_implemented", "test double")

    def list_records(self, page: PageRequest, *, status: Any = None) -> OperationResult[Page[QuarantineRecord]]:
        return OperationResult.success(Page(items=(), total=0, offset=0, limit=page.limit))


class FakeReportGenerator:
    def supported_formats(self) -> tuple[ReportFormat, ...]:
        return (ReportFormat.CSV, ReportFormat.JSON)

    def generate(self, spec: ReportSpec) -> OperationResult[ReportArtifact]:
        return OperationResult.failure("not_implemented", "test double")


class FakeReputationProvider:
    def provider_name(self) -> str:
        return "fake-reputation"

    def is_enabled(self) -> bool:
        return False

    def lookup(self, sha256: str, *, cancellation: CancellationToken | None = None) -> OperationResult[ReputationResult]:
        return OperationResult.success(
            ReputationResult(verdict=ReputationVerdict.UNKNOWN, provider="fake-reputation")
        )


@pytest.mark.parametrize(
    ("fake", "protocol"),
    [
        (FakeScanner(), IFileScanner),
        (FakeCollector(), IEventCollector),
        (FakeParser(), ILogParser),
        (FakeDetectionEngine(), IDetectionEngine),
        (FakeAlertRepository(), IAlertRepository),
        (FakeQuarantineManager(), IQuarantineManager),
        (FakeReportGenerator(), IReportGenerator),
        (FakeReputationProvider(), IReputationProvider),
    ],
)
def test_test_doubles_satisfy_protocols(fake: object, protocol: type) -> None:
    assert isinstance(fake, protocol)


def test_operation_result_semantics() -> None:
    success = OperationResult.success(42)
    assert success.ok
    assert success.unwrap() == 42

    failure = OperationResult[int].failure("disk_full", "No space", retryable=True)
    assert not failure.ok
    assert failure.error is not None
    assert failure.error.code == "disk_full"
    assert failure.error.retryable

    with pytest.raises(OperationFailure) as caught:
        failure.unwrap()
    assert caught.value.error.code == "disk_full"

    with pytest.raises(ValueError, match="both value and error"):
        OperationResult(value=1, error=OperationError(code="x", message="y"))


def test_success_none_is_not_a_failure() -> None:
    result = OperationResult.success()
    assert result.ok
    assert result.value is None
    assert result.unwrap() is None


def test_cancellation_token() -> None:
    token = CancellationToken()
    token.check()
    assert not token.is_cancelled
    token.cancel()
    assert token.is_cancelled
    with pytest.raises(OperationCancelled):
        token.check()


def test_pagination_and_parse_request_validation() -> None:
    with pytest.raises(ValueError, match="limit"):
        PageRequest(limit=0)
    with pytest.raises(ValueError, match="exactly one"):
        ParseRequest(name="auth.log", format_id="syslog")
    with pytest.raises(ValueError, match="exactly one"):
        ParseRequest(name="auth.log", format_id="syslog", path="/a", text="b")


def test_parser_outcome_summary_is_consistent() -> None:
    outcome = ParseOutcome(
        total_records=3,
        parsed_records=1,
        rejected_records=1,
        skipped_records=1,
        errors=(ParserError(record_index=1, message="bad record"),),
    )
    assert outcome.total_records == 3

    with pytest.raises(ValueError, match="cannot exceed"):
        ParseOutcome(total_records=1, parsed_records=1, rejected_records=1)


def test_file_scan_finding_enforces_classification_rules(tmp_path: Path) -> None:
    target = tmp_path / "a.bin"
    metadata = FileMetadata(
        file_path=str(target),
        file_name=target.name,
        file_size=1,
        extension=".bin",
        scan_status=FileVerdict.CLEAN,
        sha256=SHA,
    )
    with pytest.raises(ValueError, match="scan_error"):
        FileScanFinding(metadata=metadata, verdict=FileVerdict.SCAN_ERROR)
    with pytest.raises(ValueError, match="detection source"):
        FileScanFinding(metadata=metadata, verdict=FileVerdict.KNOWN_MALICIOUS)
    assert FileScanFinding(metadata=metadata, verdict=FileVerdict.CLEAN)


def test_detection_finding_requires_evidence_and_provenance() -> None:
    finding = DetectionFinding(
        rule_id="rule-1",
        rule_name="SSH brute force",
        matched_event_ids=(event().id,),
        detected_at=NOW,
        severity=Severity.HIGH,
        evidence={"count": 5},
        explanation="Five failures from one source within 60 seconds.",
        provenance=FindingProvenance.HEURISTIC_DETECTION,
        confidence=0.8,
    )
    assert finding.provenance is FindingProvenance.HEURISTIC_DETECTION

    with pytest.raises(ValueError, match="matched_event_ids"):
        DetectionFinding(
            rule_id="rule-1",
            rule_name="x",
            matched_event_ids=(),
            detected_at=NOW,
            severity=Severity.LOW,
            evidence={},
            explanation="x",
            provenance=FindingProvenance.HEURISTIC_DETECTION,
        )


def test_alert_filter_and_quarantine_eligibility() -> None:
    AlertFilter(severities=(Severity.HIGH,), statuses=(AlertStatus.NEW,))
    with pytest.raises(ValueError, match="created_to"):
        AlertFilter(created_from=NOW, created_to=NOW.replace(year=2025))
    with pytest.raises(ValueError, match="must explain"):
        QuarantineEligibility(eligible=False)


def test_report_and_reputation_values(tmp_path: Path) -> None:
    spec = ReportSpec(
        format=ReportFormat.JSON,
        sections=(ReportSection.ALERTS,),
        destination_path=str(tmp_path / "report.json"),
    )
    assert spec.filters == {}

    with pytest.raises(ValueError, match="at least one"):
        ReportSpec(
            format=ReportFormat.CSV,
            sections=(),
            destination_path=str(tmp_path / "x.csv"),
        )

    with pytest.raises(ValueError, match="score"):
        ReputationResult(
            verdict=ReputationVerdict.CLEAN,
            provider="p",
            score=1.5,
        )


def test_health_defaults_to_utc_now() -> None:
    from cerberus.contracts import ComponentHealth

    health = ComponentHealth(component="database", status=HealthStatus.HEALTHY)
    assert health.checked_at.tzinfo is not None
    assert health.checked_at <= utcnow()
