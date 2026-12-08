"""Scan orchestration and history persistence (FR-P3-008, FR-P3-009)."""

from __future__ import annotations

from pathlib import Path

import pytest

from cerberus.application.scanner import LocalFileScanner
from cerberus.application.scanning import ScanService
from cerberus.contracts.results import OperationResult
from cerberus.contracts.types import (
    CancellationToken,
    ComponentHealth,
    EngineDetection,
    PageRequest,
    ProgressCallback,
    ScanOptions,
    ScanReport,
    ScanTarget,
)
from cerberus.data.database import Database
from cerberus.data.migrations import upgrade_database
from cerberus.data.repositories import SqliteStore
from cerberus.domain.enums import FileVerdict, HealthStatus, ScanStatus, ScanType


class FakeEngine:
    def __init__(self, detections: dict[str, EngineDetection] | None = None) -> None:
        self._detections = detections or {}

    def name(self) -> str:
        return "fake-engine"

    def health(self) -> ComponentHealth:
        return ComponentHealth(
            component="fake-engine", status=HealthStatus.HEALTHY, detail="test"
        )

    def scan_file(self, path: Path) -> EngineDetection:
        return self._detections.get(
            path.name,
            EngineDetection(verdict=FileVerdict.CLEAN, detection_source="fake-engine"),
        )


class ExplodingScanner:
    def engine_name(self) -> str:
        return "exploding"

    def health(self) -> ComponentHealth:
        return ComponentHealth(component="exploding", status=HealthStatus.DEGRADED)

    def scan(
        self,
        target: ScanTarget,
        options: ScanOptions | None = None,
        *,
        progress: ProgressCallback | None = None,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[ScanReport]:
        raise RuntimeError("boom")

    def inspect(self, file: object) -> OperationResult[object]:
        return OperationResult.failure("not_supported", "not supported")


@pytest.fixture
def db(tmp_path: Path) -> Database:
    path = tmp_path / "cerberus.db"
    upgrade_database(path, tmp_path / "backups")
    database = Database(path)
    yield database
    database.dispose()


@pytest.fixture
def store(db: Database) -> SqliteStore:
    return SqliteStore(db)


@pytest.fixture
def sample(tmp_path: Path) -> Path:
    root = tmp_path / "target"
    root.mkdir()
    (root / "clean.txt").write_text("clean", encoding="utf-8")
    (root / "bad.bin").write_bytes(b"bad")
    (root / "skip.tmp").write_text("skip", encoding="utf-8")
    return root


@pytest.mark.unit
def test_run_persists_completed_scan_and_files(store: SqliteStore, sample: Path) -> None:
    service = ScanService(store, LocalFileScanner(FakeEngine()))

    result = service.run(ScanTarget(path=str(sample), kind=ScanType.FOLDER))

    assert result.error is None
    report = result.unwrap()
    assert report.result.status is ScanStatus.COMPLETED
    assert report.result.files_scanned == 3

    history = store.search_scans((), PageRequest()).unwrap()
    assert history.total == 1
    saved = history.items[0]
    assert saved.id == report.result.id
    assert saved.status is ScanStatus.COMPLETED
    assert saved.completed_at is not None

    files = store.files_for_scan(saved.id).unwrap()
    assert len(files) == 3
    assert all(item.scan_id == saved.id for item in files)
    assert all(item.sha256 for item in files)


@pytest.mark.unit
def test_run_records_threats(store: SqliteStore, sample: Path) -> None:
    engine = FakeEngine(
        {
            "bad.bin": EngineDetection(
                verdict=FileVerdict.KNOWN_MALICIOUS,
                detection_name="Test.Sig",
                detection_source="fake-engine",
            )
        }
    )
    service = ScanService(store, LocalFileScanner(engine))

    report = service.run(ScanTarget(path=str(sample), kind=ScanType.FOLDER)).unwrap()

    assert report.result.threats_detected == 1
    saved = store.search_scans((), PageRequest()).unwrap().items[0]
    assert saved.threats_detected == 1


@pytest.mark.unit
def test_configured_exclusions_are_applied(store: SqliteStore, sample: Path) -> None:
    service = ScanService(
        store,
        LocalFileScanner(FakeEngine()),
        exclusions=lambda: ("*.tmp",),
    )

    report = service.run(ScanTarget(path=str(sample), kind=ScanType.FOLDER)).unwrap()

    assert report.result.files_scanned == 2
    assert "1 excluded" in (report.result.summary or "")


@pytest.mark.unit
def test_cancelled_scan_is_persisted(store: SqliteStore, sample: Path) -> None:
    service = ScanService(store, LocalFileScanner(FakeEngine()))
    token = CancellationToken()
    token.cancel()

    report = service.run(
        ScanTarget(path=str(sample), kind=ScanType.FOLDER), cancellation=token
    ).unwrap()

    assert report.result.status is ScanStatus.CANCELLED
    saved = store.search_scans((), PageRequest()).unwrap().items[0]
    assert saved.status is ScanStatus.CANCELLED


@pytest.mark.unit
def test_invalid_target_is_persisted_as_failed(store: SqliteStore, tmp_path: Path) -> None:
    service = ScanService(store, LocalFileScanner(FakeEngine()))

    result = service.run(
        ScanTarget(path=str(tmp_path / "missing"), kind=ScanType.FILE)
    )

    assert result.error is not None
    saved = store.search_scans((), PageRequest()).unwrap().items[0]
    assert saved.status is ScanStatus.FAILED
    assert saved.completed_at is not None


@pytest.mark.unit
def test_unexpected_scanner_exception_is_persisted_as_failed(
    store: SqliteStore, sample: Path
) -> None:
    service = ScanService(store, ExplodingScanner())  # type: ignore[arg-type]

    result = service.run(ScanTarget(path=str(sample), kind=ScanType.FOLDER))

    assert result.error is not None
    assert result.error.code == "scan_failed"
    saved = store.search_scans((), PageRequest()).unwrap().items[0]
    assert saved.status is ScanStatus.FAILED


@pytest.mark.unit
def test_recover_interrupted_marks_running_scans_failed(
    store: SqliteStore, sample: Path
) -> None:
    from datetime import UTC, datetime

    from cerberus.domain.entities import ScanResult

    running = ScanResult(
        target_path=str(sample),
        scan_type=ScanType.FOLDER,
        started_at=datetime.now(UTC),
        status=ScanStatus.RUNNING,
    )
    assert store.add_scan(running).error is None
    service = ScanService(store, LocalFileScanner(FakeEngine()))

    result = service.recover_interrupted()

    assert result.error is None
    assert result.unwrap() == 1
    saved = store.search_scans((), PageRequest()).unwrap().items[0]
    assert saved.status is ScanStatus.FAILED
    assert saved.summary == "Interrupted by application exit"


@pytest.mark.unit
def test_health_and_engine_name_delegate(store: SqliteStore) -> None:
    service = ScanService(store, LocalFileScanner(FakeEngine()))
    assert service.engine_name() == "fake-engine"
    assert service.health().status is HealthStatus.HEALTHY
    assert service.configured_exclusions() == ()


@pytest.mark.unit
def test_explicit_options_exclusions_are_merged(store: SqliteStore, sample: Path) -> None:
    service = ScanService(
        store,
        LocalFileScanner(FakeEngine()),
        exclusions=lambda: ("*.tmp",),
    )
    report = service.run(
        ScanTarget(path=str(sample), kind=ScanType.FOLDER),
        ScanOptions(exclusions=("bad.bin",)),
    ).unwrap()
    assert report.result.files_scanned == 1


@pytest.mark.unit
def test_scan_service_rejects_unpersistable_scan(store: SqliteStore, sample: Path) -> None:
    """A duplicate running row cannot be inserted, so no scan starts silently."""

    class BrokenStore:
        def add_scan(self, scan: object) -> OperationResult[object]:
            return OperationResult.failure("database_error", "write refused")

    service = ScanService(BrokenStore(), LocalFileScanner(FakeEngine()))  # type: ignore[arg-type]
    result = service.run(ScanTarget(path=str(sample), kind=ScanType.FOLDER))
    assert result.error is not None
    assert result.error.code == "database_error"
