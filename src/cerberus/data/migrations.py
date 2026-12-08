"""Alembic runner, backup, and startup schema checks (FR-P2-001, FR-P2-002).

The application never opens a writable connection to an unmigrated database: startup
runs this module first, which creates a consistent backup, upgrades to head, and checks
that the stored revision is one this build knows about.
"""

from __future__ import annotations

import contextlib
import os
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.util.exc import CommandError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
ALEMBIC_DIR = PROJECT_ROOT / "alembic"


class MigrationError(RuntimeError):
    """A migration could not be applied safely."""


class StartupStatus(StrEnum):
    READY = "ready"
    CREATED = "created"
    MIGRATED = "migrated"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class MigrationOutcome:
    status: StartupStatus
    previous_revision: str | None
    current_revision: str | None
    backup_path: Path | None = None

    @property
    def migrated(self) -> bool:
        return self.status is StartupStatus.MIGRATED


def alembic_config(db_path: Path) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(ALEMBIC_DIR))
    config.set_main_option("sqlalchemy.url", f"sqlite+pysqlite:///{db_path}")
    return config


def head_revision(db_path: Path) -> str:
    script = ScriptDirectory.from_config(alembic_config(db_path))
    head = script.get_current_head()
    if head is None:
        raise MigrationError("no Alembic head revision is available")
    return head


def current_revision(db_path: Path) -> str | None:
    if not db_path.exists():
        return None
    try:
        connection = sqlite3.connect(db_path)
        try:
            row = connection.execute(
                "SELECT version_num FROM alembic_version"
            ).fetchone()
        finally:
            connection.close()
    except sqlite3.Error:
        return None
    return None if row is None else str(row[0])


def known_revision(db_path: Path, revision: str) -> bool:
    script = ScriptDirectory.from_config(alembic_config(db_path))
    try:
        return bool(script.get_revisions(revision))
    except CommandError:
        return False


def user_table_count(db_path: Path) -> int:
    if not db_path.exists():
        return 0
    try:
        connection = sqlite3.connect(db_path)
        try:
            row = connection.execute(
                "SELECT COUNT(*) FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            ).fetchone()
        finally:
            connection.close()
    except sqlite3.Error:
        return 0
    return 0 if row is None else int(row[0])


def backup_database(db_path: Path, backup_dir: Path) -> Path:
    """Create a consistent snapshot with ``VACUUM INTO`` and return its path."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    destination = backup_dir / f"cerberus-{stamp}.db"
    if destination.exists():
        raise MigrationError(f"backup destination already exists: {destination}")
    try:
        connection = sqlite3.connect(db_path)
        try:
            connection.execute("VACUUM INTO ?", (str(destination),))
        finally:
            connection.close()
    except sqlite3.Error as exc:
        raise MigrationError(f"could not back up the database: {exc}") from exc
    with contextlib.suppress(OSError):
        os.chmod(destination, 0o600)
    return destination


def upgrade_database(db_path: Path, backup_dir: Path) -> MigrationOutcome:
    """Apply migrations to ``db_path``, backing up any existing schema first.

    Raises :class:`MigrationError` on unsafe states; the caller turns that into a visible
    startup error instead of continuing with a partially migrated database.
    """
    existed = db_path.exists()
    previous = current_revision(db_path)
    head = head_revision(db_path)

    if previous == head:
        return MigrationOutcome(
            status=StartupStatus.READY,
            previous_revision=previous,
            current_revision=previous,
        )

    if previous is not None and not known_revision(db_path, previous):
        raise MigrationError(
            "the database schema is newer than this application; update Cerberus before "
            "opening this database"
        )

    if previous is None and existed and user_table_count(db_path) > 0:
        raise MigrationError(
            "the database has tables but no Alembic revision; refusing to modify it"
        )

    backup: Path | None = None
    if existed and user_table_count(db_path) > 0:
        backup = backup_database(db_path, backup_dir)

    try:
        command.upgrade(alembic_config(db_path), "head")
    except Exception as exc:  # Alembic raises many command-specific errors.
        raise MigrationError(f"migration failed: {exc}") from exc

    return MigrationOutcome(
        status=StartupStatus.CREATED if not existed else StartupStatus.MIGRATED,
        previous_revision=previous,
        current_revision=current_revision(db_path),
        backup_path=backup,
    )
