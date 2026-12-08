"""Startup, composition-root, and persistence integration tests (FR-P2-001)."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from cerberus import dev_seed
from cerberus.bootstrap import build_container
from cerberus.data.paths import AppPaths
from cerberus.domain.enums import Severity


def _paths(root: Path) -> AppPaths:
    return AppPaths(
        data_dir=root / "data",
        state_dir=root / "state",
        db_path=root / "data" / "cerberus.db",
        backup_dir=root / "data" / "backups",
        log_dir=root / "state" / "logs",
    )


@pytest.mark.integration
def test_fresh_startup_creates_and_migrates_database(tmp_path: Path) -> None:
    container = build_container(_paths(tmp_path), configure_logs=False)
    try:
        assert container.ready
        assert container.context.error is None
        assert container.outcome is not None
        assert container.outcome.current_revision == "0001"
        health = container.context.require_health()
        assert health.ok
        assert health.schema_version == "0001"
        assert health.db_path.endswith("cerberus.db")
        assert health.table_counts["security_alerts"] == 0
        assert container.paths.db_path.exists()
        assert container.services is not None
        counts = container.services.counts().unwrap()
        assert set(counts) == {"alerts", "events", "scans", "quarantine", "rules"}
        assert all(value == 0 for value in counts.values())
    finally:
        container.close()


@pytest.mark.integration
def test_seeded_data_survives_application_restart(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    first = build_container(paths, configure_logs=False)
    try:
        ok, message = dev_seed.seed_demo_data(first, force=True)
        assert ok, message
        before = first.services.dashboard().unwrap()
        assert before.alerts == 2
        assert before.events == 3
        assert before.scans == 1
        assert before.quarantine == 1
    finally:
        first.close()

    second = build_container(paths, configure_logs=False)
    try:
        after = second.services.dashboard().unwrap()
        assert after.alerts == before.alerts
        assert after.events == before.events
        assert after.scans == before.scans
        assert after.quarantine == before.quarantine
        events = second.services.events(text=None).unwrap()
        assert events.total == 3
        assert {event.severity for event in events.items} == {
            Severity.INFO,
            Severity.HIGH,
            Severity.MEDIUM,
        }
    finally:
        second.close()


@pytest.mark.integration
def test_corrupt_database_reports_visible_error(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    paths.ensure()
    paths.db_path.write_bytes(b"this is not a sqlite database")
    container = build_container(paths, configure_logs=False)
    try:
        assert not container.ready
        assert container.context.error
        assert container.context.services is None
        assert container.context.require_health().ok is False
        assert container.outcome is not None
        assert container.outcome.status.value == "error"
    finally:
        container.close()


@pytest.mark.integration
def test_unknown_schema_revision_is_refused(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    paths.ensure()
    connection = sqlite3.connect(paths.db_path)
    try:
        connection.execute("CREATE TABLE alembic_version (version_num TEXT PRIMARY KEY)")
        connection.execute("INSERT INTO alembic_version VALUES ('9999')")
        connection.commit()
    finally:
        connection.close()

    container = build_container(paths, configure_logs=False)
    try:
        assert not container.ready
        assert "newer" in (container.context.error or "")
    finally:
        container.close()


@pytest.mark.integration
def test_read_only_data_directory_reports_error(tmp_path: Path) -> None:
    root = tmp_path / "readonly"
    root.mkdir()
    paths = AppPaths(
        data_dir=tmp_path / "data",
        state_dir=tmp_path / "state",
        db_path=root / "cerberus.db",
        backup_dir=tmp_path / "data" / "backups",
        log_dir=tmp_path / "state" / "logs",
    )
    os.chmod(root, 0o500)
    try:
        if os.access(root, os.W_OK):
            pytest.skip("running with privileges that ignore directory permissions")
        container = build_container(paths, configure_logs=False)
        try:
            assert not container.ready
            assert container.context.error
        finally:
            container.close()
    finally:
        os.chmod(root, 0o700)


@pytest.mark.integration
def test_dev_seed_is_guarded_then_inserts_labeled_demo_data(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = _paths(tmp_path)
    container = build_container(paths, configure_logs=False)
    try:
        ok, message = dev_seed.seed_demo_data(container)
        assert ok, message
        assert dev_seed.seed_demo_data(container)[0] is False

        rule_count = container.services.counts().unwrap()["rules"]
        assert rule_count == 1
    finally:
        container.close()


@pytest.mark.integration
def test_dev_seed_main_requires_explicit_flag(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("CERBERUS_DEV", raising=False)
    assert dev_seed.main([]) == 2
    assert "dev-seed" in capsys.readouterr().out


@pytest.mark.unit
def test_app_paths_resolve_xdg_and_override(tmp_path: Path) -> None:
    env = {
        "XDG_DATA_HOME": str(tmp_path / "xdg-data"),
        "XDG_STATE_HOME": str(tmp_path / "xdg-state"),
    }
    paths = AppPaths.from_environment(env, home=tmp_path / "home")
    assert paths.db_path == tmp_path / "xdg-data" / "cerberus" / "cerberus.db"
    assert paths.log_dir == tmp_path / "xdg-state" / "cerberus" / "logs"

    override = AppPaths.from_environment(
        {**env, "CERBERUS_DB_PATH": str(tmp_path / "custom.db")},
        home=tmp_path / "home",
    )
    assert override.db_path == tmp_path / "custom.db"

    defaults = AppPaths.from_environment({}, home=tmp_path / "home")
    assert defaults.db_path == tmp_path / "home" / ".local" / "share" / "cerberus" / "cerberus.db"
