"""Shared test fixtures and deterministic values."""

from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def now() -> datetime:
    return datetime(2026, 12, 7, 9, 30, tzinfo=UTC)
