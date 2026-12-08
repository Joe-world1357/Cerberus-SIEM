"""Streaming SHA-256 and file metadata helpers (FR-P3-003, FR-P3-004)."""

from __future__ import annotations

import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path

from ...contracts.types import CancellationToken

DEFAULT_CHUNK_SIZE = 1024 * 1024


def sha256_file(
    path: Path,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    cancellation: CancellationToken | None = None,
) -> str:
    """Hash a file without loading it into memory.

    The cancellation token is checked between chunks so a large file cannot delay a
    user-requested cancellation indefinitely.
    """
    if chunk_size < 1:
        raise ValueError("chunk_size must be >= 1")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            if cancellation is not None:
                cancellation.check()
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def file_times(path: Path) -> tuple[datetime | None, datetime | None]:
    """Return ``(modified_at, created_at)`` as UTC-aware values when available."""
    stat = path.stat()
    modified = datetime.fromtimestamp(stat.st_mtime, tz=UTC)
    created: datetime | None
    try:
        created = datetime.fromtimestamp(stat.st_ctime, tz=UTC)
    except (OverflowError, OSError, ValueError):  # pragma: no cover - platform edge
        created = None
    return modified, created


def file_size(path: Path) -> int:
    """Return the size without following a symlink."""
    return os.lstat(path).st_size
