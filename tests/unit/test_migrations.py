"""Migration and schema parity tests for Phase 2 (FR-P2-001, FR-P2-002)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from cerberus.data import migrations, schema
from cerberus.data.models import Base
from cerberus.data.paths import AppPaths

REFERENCE = (
    Path(__file__).resolve().parents[2] / "docs" / "schema" / "0001_initial.sql"
)


@pytest.mark.unit
def test_embedded_schema_matches_published_reference() -> None:
    published = REFERENCE.read_text(encoding="utf-8")
    assert published == schema.INITIAL_SCHEMA_SQL


@pytest.mark.unit
def test_split_sql_statements_ignores_comments_and_blanks() -> None:
    statements = schema.split_sql_statements(
        "-- a comment\nCREATE TABLE one (id TEXT);\n\n-- another\nCREATE TABLE two (id TEXT);\n"
    )
    assert len(statements) == 2
    assert statements[0].startswith("CREATE TABLE one")
    assert statements[1].startswith("CREATE TABLE two")


@pytest.mark.unit
def test_migration_statements_skip_alembic_owned_table() -> None:
    statements = schema.migration_statements()
    assert all(not statement.startswith("CREATE TABLE alembic_version") for statement in statements)
    assert any("CREATE TABLE security_alerts" in statement for statement in statements)


@pytest.mark.unit
def test_orm_metadata_covers_every_reference_table() -> None:
    published = REFERENCE.read_text(encoding="utf-8")
    tables = {
        line.split()[2].strip('"')
        for line in published.splitlines()
        if line.strip().upper().startswith("CREATE TABLE")
        and "alembic_version" not in line
    }
    assert set(Base.metadata.tables) >= tables


@pytest.mark.unit
def test_migration_creates_schema_equivalent_to_reference(tmp_path: Path) -> None:
    db_path = tmp_path / "cerberus.db"
    outcome = migrations.upgrade_database(db_path, tmp_path / "backups")
    assert outcome.status is migrations.StartupStatus.CREATED
    assert outcome.current_revision == "0001"
    assert migrations.current_revision(db_path) == migrations.head_revision(db_path)

    migrated = _schema_objects(db_path)

    reference_path = tmp_path / "reference.db"
    connection = sqlite3.connect(reference_path)
    try:
        connection.executescript(REFERENCE.read_text(encoding="utf-8"))
        connection.commit()
    finally:
        connection.close()
    expected = _schema_objects(reference_path)

    # alembic_version is owned by Alembic; everything else must match exactly.
    def strip_alembic(objects: dict[str, str]) -> dict[str, str]:
        return {
            name: sql
            for name, sql in objects.items()
            if name != "alembic_version"
        }

    migrated_without_alembic = strip_alembic(migrated)
    assert migrated_without_alembic == strip_alembic(expected)


@pytest.mark.unit
def test_upgrade_is_idempotent_and_does_not_back_up_ready_database(tmp_path: Path) -> None:
    db_path = tmp_path / "cerberus.db"
    backups = tmp_path / "backups"
    first = migrations.upgrade_database(db_path, backups)
    second = migrations.upgrade_database(db_path, backups)
    assert first.status is migrations.StartupStatus.CREATED
    assert second.status is migrations.StartupStatus.READY
    assert second.backup_path is None
    assert not list(backups.glob("*.db"))


@pytest.mark.unit
def test_upgrade_refuses_database_newer_than_application(tmp_path: Path) -> None:
    db_path = tmp_path / "cerberus.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("CREATE TABLE alembic_version (version_num TEXT PRIMARY KEY)")
        connection.execute("INSERT INTO alembic_version VALUES ('9999')")
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(migrations.MigrationError, match="newer"):
        migrations.upgrade_database(db_path, tmp_path / "backups")


@pytest.mark.unit
def test_upgrade_refuses_unversioned_existing_tables(tmp_path: Path) -> None:
    db_path = tmp_path / "cerberus.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("CREATE TABLE legacy (id TEXT PRIMARY KEY)")
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(migrations.MigrationError, match="no Alembic revision"):
        migrations.upgrade_database(db_path, tmp_path / "backups")


@pytest.mark.unit
def test_backup_database_creates_readable_snapshot(tmp_path: Path) -> None:
    db_path = tmp_path / "cerberus.db"
    migrations.upgrade_database(db_path, tmp_path / "backups")
    snapshot = migrations.backup_database(db_path, tmp_path / "backups")
    assert snapshot.exists()
    connection = sqlite3.connect(snapshot)
    try:
        names = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
    finally:
        connection.close()
    assert "security_alerts" in names


@pytest.mark.unit
def test_user_table_count_and_schema_version(tmp_path: Path) -> None:
    db_path = tmp_path / "cerberus.db"
    assert migrations.user_table_count(db_path) == 0
    assert migrations.current_revision(db_path) is None
    migrations.upgrade_database(db_path, tmp_path / "backups")
    assert migrations.user_table_count(db_path) == len(schema.SCHEMA_TABLES) + 1
    assert migrations.current_revision(db_path) == "0001"


@pytest.mark.unit
def test_app_paths_creates_private_directories(tmp_path: Path) -> None:
    paths = AppPaths(
        data_dir=tmp_path / "data",
        state_dir=tmp_path / "state",
        db_path=tmp_path / "data" / "cerberus.db",
        backup_dir=tmp_path / "data" / "backups",
        log_dir=tmp_path / "state" / "logs",
    )
    paths.ensure()
    assert paths.data_dir.is_dir()
    assert paths.backup_dir.is_dir()
    assert paths.log_dir.is_dir()
    assert paths.log_file == paths.log_dir / "cerberus.log"
    paths.db_path.write_text("")
    paths.secure_database_file()


def _schema_objects(path: Path) -> dict[str, str]:
    connection = sqlite3.connect(path)
    try:
        rows = connection.execute(
            "SELECT name, sql FROM sqlite_master "
            "WHERE type IN ('table', 'index') AND sql IS NOT NULL AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    finally:
        connection.close()
    return {str(name): " ".join(str(sql).split()) for name, sql in rows}


@pytest.mark.unit
def test_downgrade_removes_schema(tmp_path: Path) -> None:
    from alembic import command

    db_path = tmp_path / "cerberus.db"
    migrations.upgrade_database(db_path, tmp_path / "backups")
    command.downgrade(migrations.alembic_config(db_path), "base")
    connection = sqlite3.connect(db_path)
    try:
        names = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
    finally:
        connection.close()
    assert "security_alerts" not in names
    assert "app_settings" not in names


@pytest.mark.unit
def test_failed_migration_leaves_existing_database_usable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "cerberus.db"
    backups = tmp_path / "backups"
    migrations.upgrade_database(db_path, backups)
    before = migrations.user_table_count(db_path)

    monkeypatch.setattr(migrations, "head_revision", lambda path: "0002")
    monkeypatch.setattr(migrations, "known_revision", lambda path, revision: True)

    def fail(config: object, revision: str) -> None:
        raise RuntimeError("bad migration")

    monkeypatch.setattr(migrations.command, "upgrade", fail)

    with pytest.raises(migrations.MigrationError, match="migration failed"):
        migrations.upgrade_database(db_path, backups)

    assert migrations.current_revision(db_path) == "0001"
    assert migrations.user_table_count(db_path) == before
    assert list(backups.glob("*.db"))
