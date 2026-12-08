"""Repository behaviour against a real migrated SQLite database (FR-P2-004)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from cerberus.contracts.results import OperationResult
from cerberus.contracts.types import AlertFilter, AuditEntry, PageRequest
from cerberus.data.database import Database
from cerberus.data.migrations import upgrade_database
from cerberus.data.repositories import (
    SqliteAuditRepository,
    SqliteSettingsRepository,
    SqliteStore,
)
from cerberus.domain.entities import (
    DetectionRule,
    FileMetadata,
    Investigation,
    LogEvent,
    QuarantineRecord,
    ScanResult,
    SecurityAlert,
)
from cerberus.domain.enums import (
    AlertStatus,
    FileVerdict,
    InvestigationStatus,
    QuarantineStatus,
    ScanStatus,
    ScanType,
    Severity,
)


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


def v(now: datetime) -> datetime:
    return now.replace(tzinfo=UTC) if now.tzinfo is None else now


def make_scan(now: datetime, *, status: ScanStatus = ScanStatus.COMPLETED) -> ScanResult:
    return ScanResult(
        target_path="/tmp/sample",
        scan_type=ScanType.FOLDER,
        started_at=v(now),
        completed_at=v(now) + timedelta(minutes=2),
        status=status,
        files_scanned=3,
        threats_detected=1,
        errors_count=0,
        summary="sample",
    )


def make_file(scan_id: str, now: datetime, *, path: str = "/tmp/sample/a.bin") -> FileMetadata:
    return FileMetadata(
        scan_id=scan_id,
        file_path=path,
        file_name=path.rsplit("/", 1)[-1],
        file_size=10,
        extension=".bin",
        modified_at=v(now),
        sha256="c" * 64,
        scan_status=FileVerdict.CLEAN,
    )


def make_event(now: datetime, **overrides: object) -> LogEvent:
    data: dict[str, object] = {
        "timestamp": v(now),
        "source": "journald",
        "category": "authentication",
        "event_type": "login_failed",
        "severity": Severity.MEDIUM,
        "message": "failed login",
        "host": "host-1",
        "metadata": {"attempts": 3},
    }
    data.update(overrides)
    return LogEvent(**data)  # type: ignore[arg-type]


def make_alert(now: datetime, **overrides: object) -> SecurityAlert:
    data: dict[str, object] = {
        "title": "Brute force",
        "description": "Repeated failures",
        "severity": Severity.HIGH,
        "detection_source": "engine",
        "detection_type": "brute_force",
        "created_at": v(now),
        "updated_at": v(now),
        "evidence": {"count": 5},
    }
    data.update(overrides)
    return SecurityAlert(**data)  # type: ignore[arg-type]


def test_scan_repository_crud_and_search(store: SqliteStore, now: datetime) -> None:
    scans = store.scans
    scan = make_scan(now)
    assert scans.add(scan).ok
    found = scans.get(scan.id).unwrap()
    assert found == scan
    assert scans.count().unwrap() == 1

    updated = make_scan(now, status=ScanStatus.FAILED)
    updated = ScanResult(
        target_path=updated.target_path,
        scan_type=updated.scan_type,
        started_at=updated.started_at,
        completed_at=None,
        status=ScanStatus.FAILED,
        id=scan.id,
    )
    assert scans.update(updated).unwrap().status is ScanStatus.FAILED
    page = scans.search([ScanStatus.FAILED]).unwrap()
    assert page.total == 1
    assert scans.list(PageRequest(limit=1)).unwrap().items[0].id == scan.id
    assert scans.delete(scan.id).ok
    assert scans.get(scan.id).unwrap() is None
    assert not scans.delete(scan.id).ok


def test_scan_repository_duplicate_id_is_integrity_error(store: SqliteStore, now: datetime) -> None:
    scan = make_scan(now)
    assert store.scans.add(scan).ok
    duplicate = store.scans.add(scan)
    assert duplicate.error is not None
    assert duplicate.error.code == "integrity_error"


def test_file_repository_relationships_and_cascade(store: SqliteStore, now: datetime) -> None:
    scan = make_scan(now)
    store.scans.add(scan)
    item = make_file(scan.id, now)
    assert store.files.add(item).ok
    assert [f.id for f in store.files.for_scan(scan.id).unwrap()] == [item.id]
    assert [f.id for f in store.files.find_by_sha256("c" * 64).unwrap()] == [item.id]

    duplicate = make_file(scan.id, now)
    assert store.files.add(duplicate).error is not None
    store.scans.delete(scan.id)
    assert store.files.for_scan(scan.id).unwrap() == ()


def test_file_repository_rejects_invalid_relation(store: SqliteStore, now: datetime) -> None:
    orphan = make_file("00000000-0000-4000-8000-000000000000", now)
    result = store.files.add(orphan)
    assert result.error is not None
    assert result.error.code == "integrity_error"


def test_event_repository_search_metrics_and_purge(store: SqliteStore, now: datetime) -> None:
    events = store.events
    low = make_event(now, severity=Severity.LOW, source="auth.log")
    high = make_event(v(now) + timedelta(minutes=1), severity=Severity.HIGH, message="shell")
    assert events.add(low).ok
    assert events.add(high).ok

    page = events.search(text="shell").unwrap()
    assert page.total == 1 and page.items[0].id == high.id
    assert [e.id for e in events.search(severities=[Severity.LOW]).unwrap().items] == [low.id]
    assert [e.id for e in events.search(sources=["auth.log"]).unwrap().items] == [low.id]
    assert events.severity_counts().unwrap()["high"] == 1
    assert events.sources().unwrap() == ("auth.log", "journald")
    assert events.count_since(v(now) + timedelta(seconds=30)).unwrap() == 1
    assert events.count_before(v(now) + timedelta(seconds=30)).unwrap() == 1
    assert events.purge_before(v(now) + timedelta(seconds=30)).unwrap() == 1
    assert events.count().unwrap() == 1


def test_alert_repository_filters_links_and_status_history(
    store: SqliteStore, now: datetime
) -> None:
    event = make_event(now)
    store.events.add(event)
    alert = make_alert(now, related_event_ids=(event.id,))
    assert store.alerts.add(alert).ok
    assert [e.id for e in store.alerts.events_for(alert.id).unwrap()] == [event.id]

    assert store.alerts.search(AlertFilter(severities=(Severity.HIGH,))).unwrap().total == 1
    assert store.alerts.search(AlertFilter(statuses=(AlertStatus.NEW,))).unwrap().total == 1
    assert store.alerts.search(AlertFilter(text="brute")).unwrap().total == 1
    assert (
        store.alerts.search(AlertFilter(event_categories=("authentication",))).unwrap().total
        == 1
    )
    assert store.alerts.search(AlertFilter(detection_sources=("engine",))).unwrap().total == 1
    assert store.alerts.detection_sources().unwrap() == ("engine",)
    assert store.alerts.severity_counts().unwrap()["high"] == 1

    changed_at = v(now) + timedelta(minutes=1)
    renamed = SecurityAlert(
        title="Brute force (triaged)",
        description=alert.description,
        severity=Severity.CRITICAL,
        detection_source=alert.detection_source,
        detection_type=alert.detection_type,
        created_at=alert.created_at,
        updated_at=changed_at,
        id=alert.id,
        status=AlertStatus.UNDER_INVESTIGATION,
        evidence=alert.evidence,
        related_event_ids=alert.related_event_ids,
    )
    updated = store.alerts.update(renamed)
    assert updated.ok
    assert updated.unwrap().status is AlertStatus.UNDER_INVESTIGATION

    result = store.alerts.change_status(
        alert.id, AlertStatus.RESOLVED, changed_at=changed_at, note="done"
    )
    assert result.ok
    history = store.alerts.status_history(alert.id).unwrap()
    assert history[-1].to_status is AlertStatus.RESOLVED
    assert history[-1].note == "done"
    assert store.audit.for_entity("security_alert", alert.id).unwrap()


def test_alert_repository_invalid_relations(store: SqliteStore, now: datetime) -> None:
    alert = make_alert(now, related_event_ids=("00000000-0000-4000-8000-000000000000",))
    result = store.alerts.add(alert)
    assert result.error is not None
    assert result.error.code == "invalid_relation"

    plain = make_alert(now)
    store.alerts.add(plain)
    assert (
        store.alerts.link_events(
            plain.id, ["00000000-0000-4000-8000-000000000000"]
        ).error.code
        == "invalid_relation"
    )
    assert store.alerts.link_events("missing", []).error.code == "not_found"


def test_rule_repository(store: SqliteStore, now: datetime) -> None:
    rules = store.rules
    rule = DetectionRule(
        name="rule-one",
        description="desc",
        rule_type="threshold",
        severity=Severity.HIGH,
        definition={"count": 5},
    )
    assert rules.add(rule).ok
    assert [r.id for r in rules.enabled().unwrap()] == [rule.id]
    assert rules.enabled_count().unwrap() == 1
    assert rules.list().unwrap().total == 1

    disabled = DetectionRule(
        name=rule.name,
        description=rule.description,
        rule_type=rule.rule_type,
        severity=rule.severity,
        definition=rule.definition,
        id=rule.id,
        enabled=False,
        version=2,
    )
    assert rules.update(disabled).unwrap().enabled is False
    assert rules.enabled_count().unwrap() == 0


def test_investigation_repository_links(store: SqliteStore, now: datetime) -> None:
    event = make_event(now)
    store.events.add(event)
    alert = make_alert(now)
    store.alerts.add(alert)
    case = Investigation(
        title="Case", description="", created_at=v(now), updated_at=v(now)
    )
    assert store.investigations.add(case).ok
    assert store.investigations.link_alerts(case.id, [alert.id]).ok
    assert store.investigations.link_events(case.id, [event.id]).ok
    assert [a.id for a in store.investigations.alerts_for(case.id).unwrap()] == [alert.id]
    assert [e.id for e in store.investigations.events_for(case.id).unwrap()] == [event.id]
    page = store.investigations.search([InvestigationStatus.OPEN]).unwrap()
    assert page.total == 1

    assert store.investigations.link_alerts(case.id, ["missing"]).error.code == "invalid_relation"
    assert store.investigations.link_events("missing", []).error.code == "not_found"
    assert store.investigations.alerts_for("missing").error.code == "not_found"
    assert store.investigations.events_for("missing").error.code == "not_found"


def test_quarantine_repository(store: SqliteStore, now: datetime) -> None:
    record = QuarantineRecord(
        original_path="/tmp/bad.bin",
        stored_path="/var/lib/cerberus/bad.bin",
        sha256="d" * 64,
        quarantine_time=v(now),
        status=QuarantineStatus.QUARANTINED,
    )
    assert store.quarantine.add(record).ok
    assert store.quarantine.search([QuarantineStatus.QUARANTINED]).unwrap().total == 1
    assert store.quarantine.search([QuarantineStatus.RESTORED]).unwrap().total == 0


def test_settings_repository(store: SqliteStore) -> None:
    settings = SqliteSettingsRepository(store.database)
    assert settings.get("missing").unwrap() is None
    assert settings.set("theme", {"name": "dark"}).ok
    assert settings.get("theme").unwrap() == {"name": "dark"}
    assert settings.all().unwrap() == {"theme": {"name": "dark"}}
    assert settings.set("theme", {"name": "light"}).ok
    assert settings.get("theme").unwrap() == {"name": "light"}
    assert settings.delete("theme").ok
    assert settings.get("theme").unwrap() is None
    assert settings.get("").error.code == "validation_error"
    assert settings.set("", 1).error.code == "validation_error"
    assert settings.set("bad", object()).error.code == "validation_error"


def test_audit_repository(store: SqliteStore, now: datetime) -> None:
    audit = SqliteAuditRepository(store.database)
    entry = AuditEntry(
        entity_type="alert",
        entity_id="abc",
        action="created",
        actor="tester",
        recorded_at=v(now),
        detail={"k": "v"},
    )
    assert audit.record(entry).ok
    entries = audit.for_entity("alert", "abc").unwrap()
    assert entries[0].detail == {"k": "v"}


def test_repository_result_helpers() -> None:
    from cerberus.data.repositories.base import failure_for

    assert failure_for(ValueError("bad")).error.code == "validation_error"
    assert failure_for(RuntimeError("boom")).error.code == "database_error"
    assert isinstance(failure_for(RuntimeError("boom")), OperationResult)
