"""SQLite engine, connection pragmas, and unit of work (FR-P2-001).

Every connection enables foreign keys and the WAL journal. Repositories own transaction
boundaries through :meth:`Database.session`, so callers never commit directly.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, event, text
from sqlalchemy.engine import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .paths import DB_FILE_MODE

PRAGMA_STATEMENTS = (
    "PRAGMA foreign_keys = ON",
    "PRAGMA journal_mode = WAL",
    "PRAGMA synchronous = NORMAL",
    "PRAGMA busy_timeout = 5000",
    "PRAGMA temp_store = MEMORY",
)

COUNTED_TABLES = (
    "scan_results",
    "file_metadata",
    "log_events",
    "security_alerts",
    "detection_rules",
    "investigations",
    "quarantine_records",
    "audit_log",
)


def sqlite_url(path: Path) -> str:
    return f"sqlite+pysqlite:///{path}"


def _install_pragmas(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection: object, _record: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        try:
            for statement in PRAGMA_STATEMENTS:
                cursor.execute(statement)
        finally:
            cursor.close()


def create_database_engine(path: Path, *, echo: bool = False) -> Engine:
    engine = create_engine(
        sqlite_url(path),
        echo=echo,
        future=True,
        connect_args={"check_same_thread": False, "timeout": 5.0},
    )
    _install_pragmas(engine)
    return engine


class Database:
    """Owns the SQLAlchemy engine and a session factory for one database file."""

    def __init__(self, path: Path, *, echo: bool = False) -> None:
        self.path = path
        self.engine = create_database_engine(path, echo=echo)
        self._factory = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
            autoflush=False,
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def dispose(self) -> None:
        self.engine.dispose()

    def schema_version(self) -> str | None:
        with self.engine.connect() as connection:
            try:
                row = connection.execute(
                    text("SELECT version_num FROM alembic_version")
                ).first()
            except Exception:
                return None
            return None if row is None else str(row[0])

    def table_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        with self.engine.connect() as connection:
            for table in COUNTED_TABLES:
                try:
                    value = connection.execute(
                        text(f"SELECT COUNT(*) FROM {table}")  # noqa: S608 - fixed allowlist
                    ).scalar_one()
                except Exception:
                    counts[table] = 0
                    continue
                counts[table] = int(value)
        return counts

    def apply_file_permissions(self) -> None:
        import os

        if self.path.exists():
            os.chmod(self.path, DB_FILE_MODE)
        for suffix in ("-wal", "-shm"):
            sidecar = self.path.with_name(self.path.name + suffix)
            if sidecar.exists():
                os.chmod(sidecar, DB_FILE_MODE)
