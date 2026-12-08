"""UTC timestamp helpers for SQLite text columns.

The schema stores ISO-8601 UTC text with millisecond precision and a ``Z`` suffix,
for example ``2026-12-07T09:30:00.000Z``. Domain objects always carry aware datetimes.
"""

from __future__ import annotations

from datetime import UTC, datetime

ISO_FORMAT = "%Y-%m-%dT%H:%M:%S.%f"


def utcnow() -> datetime:
    return datetime.now(UTC)


def to_iso(value: datetime) -> str:
    """Serialize an aware datetime as canonical UTC text."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    utc = value.astimezone(UTC)
    return utc.strftime(ISO_FORMAT)[:-3] + "Z"


def from_iso(value: str) -> datetime:
    """Parse canonical UTC text (also tolerates ``+00:00`` offsets)."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def optional_to_iso(value: datetime | None) -> str | None:
    return None if value is None else to_iso(value)


def optional_from_iso(value: str | None) -> datetime | None:
    return None if value is None else from_iso(value)
