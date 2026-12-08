"""Streaming SHA-256 behaviour (FR-P3-003, FR-P3-004)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from cerberus.application.scanner.hashing import file_times, sha256_file
from cerberus.contracts.types import CancellationToken


@pytest.mark.unit
def test_sha256_matches_independent_hash(tmp_path: Path) -> None:
    payload = b"cerberus streaming hash test\n" * 5000
    path = tmp_path / "sample.bin"
    path.write_bytes(payload)

    assert sha256_file(path) == hashlib.sha256(payload).hexdigest()


@pytest.mark.unit
def test_sha256_is_chunk_size_independent(tmp_path: Path) -> None:
    path = tmp_path / "sample.bin"
    path.write_bytes(b"x" * 10_000)

    expected = hashlib.sha256(b"x" * 10_000).hexdigest()
    assert sha256_file(path, chunk_size=1) == expected
    assert sha256_file(path, chunk_size=7) == expected


@pytest.mark.unit
def test_sha256_rejects_invalid_chunk_size(tmp_path: Path) -> None:
    path = tmp_path / "sample.bin"
    path.write_bytes(b"data")
    with pytest.raises(ValueError):
        sha256_file(path, chunk_size=0)


@pytest.mark.unit
def test_sha256_honours_cancellation(tmp_path: Path) -> None:
    path = tmp_path / "sample.bin"
    path.write_bytes(b"x" * 10)
    token = CancellationToken()
    token.cancel()
    with pytest.raises(Exception, match="cancelled"):
        sha256_file(path, cancellation=token)


@pytest.mark.unit
def test_file_times_and_size(tmp_path: Path) -> None:
    path = tmp_path / "sample.txt"
    path.write_text("hello", encoding="utf-8")
    modified, created = file_times(path)
    assert modified is not None and modified.tzinfo is not None
    assert created is not None and created.tzinfo is not None
