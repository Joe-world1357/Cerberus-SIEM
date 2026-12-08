"""Filesystem locations for Cerberus (FR-P2-001).

All state lives under XDG directories. Directories created by Cerberus are owner-only
(0700) and the database file is 0600, matching the security boundary in
``docs/03-database-design.md``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_DIRNAME = "cerberus"

DATA_DIR_MODE = 0o700
DB_FILE_MODE = 0o600


def _xdg(env: dict[str, str], key: str, default: Path) -> Path:
    value = env.get(key, "").strip()
    if value:
        return Path(value).expanduser()
    return default


@dataclass(frozen=True, slots=True)
class AppPaths:
    """Resolved writable locations for one user."""

    data_dir: Path
    state_dir: Path
    db_path: Path
    backup_dir: Path
    log_dir: Path

    @classmethod
    def from_environment(
        cls,
        env: dict[str, str] | None = None,
        home: Path | None = None,
    ) -> AppPaths:
        environment = dict(os.environ if env is None else env)
        home_dir = Path.home() if home is None else home
        data_root = _xdg(environment, "XDG_DATA_HOME", home_dir / ".local" / "share")
        state_root = _xdg(environment, "XDG_STATE_HOME", home_dir / ".local" / "state")
        data_dir = data_root / APP_DIRNAME
        state_dir = state_root / APP_DIRNAME

        override = environment.get("CERBERUS_DB_PATH", "").strip()
        db_path = Path(override).expanduser() if override else data_dir / "cerberus.db"

        return cls(
            data_dir=data_dir,
            state_dir=state_dir,
            db_path=db_path,
            backup_dir=data_dir / "backups",
            log_dir=state_dir / "logs",
        )

    @property
    def log_file(self) -> Path:
        return self.log_dir / "cerberus.log"

    def ensure(self) -> None:
        """Create the Cerberus-owned directories with owner-only permissions."""
        for directory in (self.data_dir, self.backup_dir, self.log_dir):
            directory.mkdir(parents=True, exist_ok=True, mode=DATA_DIR_MODE)
            _harden_directory(directory)
        self.db_path.parent.mkdir(parents=True, exist_ok=True, mode=DATA_DIR_MODE)

    def secure_database_file(self) -> None:
        if self.db_path.exists():
            os.chmod(self.db_path, DB_FILE_MODE)
        for suffix in ("-wal", "-shm"):
            sidecar = self.db_path.with_name(self.db_path.name + suffix)
            if sidecar.exists():
                os.chmod(sidecar, DB_FILE_MODE)


def _harden_directory(directory: Path) -> None:
    try:
        os.chmod(directory, DATA_DIR_MODE)
    except OSError:
        # A read-only or foreign-owned directory is reported later when opening the DB.
        return
