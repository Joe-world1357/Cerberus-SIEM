"""Local file/folder scanner behaviour (FR-P3-001..FR-P3-010)."""

from __future__ import annotations

import hashlib
import os
from collections.abc import Sequence
from pathlib import Path

import pytest

from cerberus.application.scanner import LocalFileScanner
from cerberus.contracts.types import (
    CancellationToken,
    ComponentHealth,
    EngineDetection,
    ProgressUpdate,
    ScanOptions,
    ScanTarget,
)
from cerberus.domain.enums import FileVerdict, HealthStatus, ScanStatus, ScanType


class FakeEngine:
    def __init__(
        self,
        detections: dict[str, EngineDetection] | None = None,
        *,
        cancel_token: CancellationToken | None = None,
        fail: bool = False,
    ) -> None:
        self.calls: list[Path] = []
        self._detections = detections or {}
        self._cancel_token = cancel_token
        self._fail = fail

    def name(self) -> str:
        return "fake-engine"

    def health(self) -> ComponentHealth:
        return ComponentHealth(
            component="fake-engine",
            status=HealthStatus.HEALTHY,
            detail="test double",
        )

    def scan_file(self, path: Path) -> EngineDetection:
        self.calls.append(path)
        if self._fail:
            raise RuntimeError("engine exploded")
        if self._cancel_token is not None:
            self._cancel_token.cancel()
            self._cancel_token = None
        return self._detections.get(
            path.name,
            EngineDetection(verdict=FileVerdict.CLEAN, detection_source="fake-engine"),
        )


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = tmp_path / "root"
    (root / "sub").mkdir(parents=True)
    (root / "a.txt").write_text("alpha", encoding="utf-8")
    (root / "sub" / "b.bin").write_bytes(b"beta")
    (root / "sub" / "c.log").write_text("gamma", encoding="utf-8")
    (root / "skip.tmp").write_text("skip", encoding="utf-8")
    (root / "link.txt").symlink_to(root / "a.txt")
    (root / "sub" / "cycle").symlink_to(root)
    return root


@pytest.mark.unit
def test_recursive_folder_scan_collects_metadata_and_hashes(tree: Path) -> None:
    engine = FakeEngine(
        {
            "b.bin": EngineDetection(
                verdict=FileVerdict.KNOWN_MALICIOUS,
                detection_name="Test.Signature",
                detection_source="fake-engine",
            )
        }
    )
    scanner = LocalFileScanner(engine, exclusions=("*.tmp",))
    updates: list[ProgressUpdate] = []

    result = scanner.scan(
        ScanTarget(path=str(tree), kind=ScanType.FOLDER),
        ScanOptions(recursive=True),
        progress=updates.append,
    )

    assert result.error is None
    report = result.unwrap()
    assert report.result.status is ScanStatus.COMPLETED
    assert report.result.files_scanned == 3
    assert report.result.threats_detected == 1
    assert report.result.errors_count == 0
    assert [finding.metadata.file_name for finding in report.findings] == [
        "a.txt",
        "b.bin",
        "c.log",
    ]
    alpha = report.findings[0].metadata
    assert alpha.sha256 == hashlib.sha256(b"alpha").hexdigest()
    assert alpha.file_size == 5
    assert alpha.extension == ".txt"
    assert alpha.modified_at is not None
    assert report.findings[1].verdict is FileVerdict.KNOWN_MALICIOUS
    assert report.findings[1].detection_name == "Test.Signature"
    assert len(engine.calls) == 3
    assert updates
    assert updates[-1].files_processed == 3
    assert updates[-1].fraction == 1.0


@pytest.mark.unit
def test_non_recursive_scan_visits_only_top_level_files(tree: Path) -> None:
    engine = FakeEngine()
    scanner = LocalFileScanner(engine, exclusions=("*.tmp",))

    result = scanner.scan(
        ScanTarget(path=str(tree), kind=ScanType.FOLDER),
        ScanOptions(recursive=False),
    )

    assert result.error is None
    report = result.unwrap()
    assert [finding.metadata.file_name for finding in report.findings] == ["a.txt"]


@pytest.mark.unit
def test_follow_symlinks_avoids_directory_cycles(tree: Path) -> None:
    engine = FakeEngine()
    scanner = LocalFileScanner(engine)

    result = scanner.scan(
        ScanTarget(path=str(tree), kind=ScanType.FOLDER),
        ScanOptions(follow_symlinks=True),
    )

    assert result.error is None
    report = result.unwrap()
    names = [finding.metadata.file_name for finding in report.findings]
    assert names.count("a.txt") >= 1
    assert len(names) < 20


@pytest.mark.unit
def test_single_file_target_and_excluded_file(tmp_path: Path) -> None:
    target_file = tmp_path / "single.txt"
    target_file.write_text("data", encoding="utf-8")
    engine = FakeEngine()
    scanner = LocalFileScanner(engine)

    result = scanner.scan(ScanTarget(path=str(target_file), kind=ScanType.FILE))
    assert result.error is None
    report = result.unwrap()
    assert report.result.scan_type is ScanType.FILE
    assert len(report.findings) == 1

    excluded = scanner.scan(
        ScanTarget(path=str(target_file), kind=ScanType.FILE),
        ScanOptions(exclusions=("single.txt",)),
    )
    assert excluded.error is None
    assert excluded.unwrap().findings == ()
    assert "1 excluded" in (excluded.unwrap().result.summary or "")


@pytest.mark.unit
def test_invalid_targets_are_explicit_failures(tmp_path: Path) -> None:
    scanner = LocalFileScanner(FakeEngine())
    missing = scanner.scan(ScanTarget(path=str(tmp_path / "nope"), kind=ScanType.FILE))
    assert missing.error is not None
    assert missing.error.code == "not_found"

    wrong_kind = scanner.scan(ScanTarget(path=str(tmp_path), kind=ScanType.FILE))
    assert wrong_kind.error is not None
    assert wrong_kind.error.code == "invalid_target"

    wrong_folder = scanner.scan(
        ScanTarget(path=str(tmp_path / "missing-dir"), kind=ScanType.FOLDER)
    )
    assert wrong_folder.error is not None


@pytest.mark.unit
def test_invalid_exclusion_option_is_rejected(tree: Path) -> None:
    scanner = LocalFileScanner(FakeEngine())
    result = scanner.scan(
        ScanTarget(path=str(tree), kind=ScanType.FOLDER),
        ScanOptions(exclusions=("bad\x00pattern",)),
    )
    assert result.error is not None
    assert result.error.code == "validation_error"


@pytest.mark.unit
def test_oversized_files_are_skipped_not_scanned(tree: Path) -> None:
    engine = FakeEngine()
    scanner = LocalFileScanner(engine)

    result = scanner.scan(
        ScanTarget(path=str(tree), kind=ScanType.FOLDER),
        ScanOptions(max_file_size_bytes=1),
    )

    assert result.error is None
    report = result.unwrap()
    assert engine.calls == []
    assert report.findings
    assert all(finding.verdict is FileVerdict.SKIPPED for finding in report.findings)
    assert all(finding.metadata.error_detail for finding in report.findings)


@pytest.mark.unit
def test_engine_failure_is_never_clean(tree: Path) -> None:
    scanner = LocalFileScanner(FakeEngine(fail=True))
    result = scanner.scan(ScanTarget(path=str(tree), kind=ScanType.FOLDER))

    assert result.error is None
    report = result.unwrap()
    assert report.findings
    assert all(finding.verdict is FileVerdict.SCAN_ERROR for finding in report.findings)
    assert all(finding.error for finding in report.findings)
    assert report.result.errors_count == len(report.findings)
    assert report.result.threats_detected == 0


@pytest.mark.unit
def test_engine_error_detection_is_preserved(tree: Path) -> None:
    engine = FakeEngine(
        {
            "a.txt": EngineDetection(
                verdict=FileVerdict.SCAN_ERROR,
                detection_source="fake-engine",
                error="database unavailable",
            )
        }
    )
    scanner = LocalFileScanner(engine)
    report = scanner.scan(ScanTarget(path=str(tree), kind=ScanType.FOLDER)).unwrap()
    finding = next(f for f in report.findings if f.metadata.file_name == "a.txt")
    assert finding.verdict is FileVerdict.SCAN_ERROR
    assert finding.metadata.scan_status is FileVerdict.SCAN_ERROR
    assert finding.error == "database unavailable"


@pytest.mark.unit
def test_cancellation_before_start(tree: Path) -> None:
    token = CancellationToken()
    token.cancel()
    scanner = LocalFileScanner(FakeEngine())

    result = scanner.scan(
        ScanTarget(path=str(tree), kind=ScanType.FOLDER),
        cancellation=token,
    )

    assert result.error is None
    report = result.unwrap()
    assert report.result.status is ScanStatus.CANCELLED
    assert report.findings == ()
    assert "cancelled" in (report.result.summary or "").lower()


@pytest.mark.unit
def test_cancellation_mid_scan_keeps_partial_results(tree: Path) -> None:
    token = CancellationToken()
    scanner = LocalFileScanner(FakeEngine(cancel_token=token))

    result = scanner.scan(
        ScanTarget(path=str(tree), kind=ScanType.FOLDER),
        cancellation=token,
    )

    assert result.error is None
    report = result.unwrap()
    assert report.result.status is ScanStatus.CANCELLED
    assert len(report.findings) == 1


@pytest.mark.unit
def test_permission_errors_are_reported(tree: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("root bypasses permission checks")
    blocked_dir = tree / "blocked"
    blocked_dir.mkdir()
    (blocked_dir / "secret.txt").write_text("secret", encoding="utf-8")
    unreadable = tree / "unreadable.txt"
    unreadable.write_text("unreadable", encoding="utf-8")
    unreadable.chmod(0o000)
    blocked_dir.chmod(0o000)
    try:
        scanner = LocalFileScanner(FakeEngine())
        result = scanner.scan(ScanTarget(path=str(tree), kind=ScanType.FOLDER))
    finally:
        blocked_dir.chmod(0o755)
        unreadable.chmod(0o644)

    assert result.error is None
    report = result.unwrap()
    assert report.issues
    assert any(issue.path == str(blocked_dir) for issue in report.issues)
    hashed_error = [
        finding for finding in report.findings if finding.metadata.file_path.endswith("unreadable.txt")
    ]
    assert hashed_error
    assert hashed_error[0].verdict is FileVerdict.SCAN_ERROR
    assert report.result.errors_count >= 2


@pytest.mark.unit
def test_inspect_rehashes_existing_file(tmp_path: Path) -> None:
    from cerberus.domain.entities import FileMetadata

    path = tmp_path / "inspect.txt"
    path.write_text("payload", encoding="utf-8")
    scanner = LocalFileScanner(FakeEngine())
    record = FileMetadata(
        file_path=str(path),
        file_name=path.name,
        file_size=0,
        extension=".txt",
        scan_status=FileVerdict.CLEAN,
    )

    result = scanner.inspect(record)
    assert result.error is None
    inspected = result.unwrap()
    assert inspected.file_size == len("payload")
    assert inspected.sha256 == hashlib.sha256(b"payload").hexdigest()

    missing = scanner.inspect(
        FileMetadata(
            file_path=str(tmp_path / "missing.txt"),
            file_name="missing.txt",
            file_size=0,
            extension=".txt",
            scan_status=FileVerdict.CLEAN,
        )
    )
    assert missing.error is not None
    assert missing.error.code == "not_found"


@pytest.mark.unit
def test_health_and_engine_name_delegate() -> None:
    scanner = LocalFileScanner(FakeEngine())
    assert scanner.engine_name() == "fake-engine"
    assert scanner.health().status is HealthStatus.HEALTHY


@pytest.mark.unit
def test_summary_lists_counters(tree: Path) -> None:
    scanner = LocalFileScanner(FakeEngine())
    report = scanner.scan(
        ScanTarget(path=str(tree), kind=ScanType.FOLDER),
        ScanOptions(exclusions=("*.tmp",)),
    ).unwrap()
    summary = report.result.summary or ""
    assert "3 files scanned" in summary
    assert "0 threats" in summary
    assert "1 excluded" in summary
    assert isinstance(report.issues, tuple)


@pytest.mark.unit
def test_scan_report_issues_are_validated() -> None:
    from cerberus.contracts.types import ScanIssue

    with pytest.raises(TypeError):
        ScanIssue(path="", message="empty path")


@pytest.mark.unit
def test_engine_detection_validation() -> None:
    with pytest.raises(ValueError):
        EngineDetection(verdict=FileVerdict.SCAN_ERROR)
    with pytest.raises(ValueError):
        EngineDetection(verdict=FileVerdict.KNOWN_MALICIOUS)
    with pytest.raises(TypeError):
        EngineDetection(verdict="clean")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        EngineDetection(
            verdict=FileVerdict.CLEAN, detection_source=1  # type: ignore[arg-type]
        )


@pytest.mark.unit
def test_exclusions_apply_to_nested_components(tree: Path) -> None:
    scanner = LocalFileScanner(FakeEngine())
    report = scanner.scan(
        ScanTarget(path=str(tree), kind=ScanType.FOLDER),
        ScanOptions(exclusions=("sub/*.log",)),
    ).unwrap()
    names = [finding.metadata.file_name for finding in report.findings]
    assert "c.log" not in names
    assert "a.txt" in names


def _names(findings: Sequence[object]) -> list[str]:
    return [getattr(item, "metadata").file_name for item in findings]
