"""Typed configuration over the ``app_settings`` table (FR-P2-006).

Durable preferences live in SQLite. Window geometry and theme stay in QSettings because
they are UI-only; security and retention settings live here.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ..contracts.results import OperationResult
from .ports import SettingsStore
from .scanner.exclusions import ExclusionError, normalize_exclusions

LOG_LEVEL_KEY = "logging.level"
RETENTION_ENABLED_KEY = "retention.enabled"
RETENTION_EVENTS_DAYS_KEY = "retention.events_days"
RETENTION_ALERTS_DAYS_KEY = "retention.alerts_days"
SCAN_EXCLUSIONS_KEY = "scan.exclusions"

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

DEFAULTS: dict[str, Any] = {
    LOG_LEVEL_KEY: "INFO",
    RETENTION_ENABLED_KEY: False,
    RETENTION_EVENTS_DAYS_KEY: 30,
    RETENTION_ALERTS_DAYS_KEY: 90,
    SCAN_EXCLUSIONS_KEY: [],
}


class ConfigService:
    """Validated getters and setters with explicit defaults."""

    def __init__(self, store: SettingsStore) -> None:
        self._store = store

    def get(self, key: str) -> OperationResult[Any]:
        result = self._store.get(key)
        if result.error is not None:
            return OperationResult.failure(
                result.error.code, result.error.message, detail=result.error.detail
            )
        value = result.value
        return OperationResult.success(DEFAULTS.get(key) if value is None else value)

    def set(self, key: str, value: Any) -> OperationResult[None]:
        return self._store.set(key, value)

    def all(self) -> OperationResult[dict[str, Any]]:
        result = self._store.all()
        if result.error is not None:
            return OperationResult.failure(
                result.error.code, result.error.message, detail=result.error.detail
            )
        merged = dict(DEFAULTS)
        merged.update(result.value or {})
        return OperationResult.success(merged)

    def get_bool(self, key: str) -> bool:
        default = bool(DEFAULTS.get(key, False))
        value = self.get(key)
        if value.error is not None or not isinstance(value.value, bool):
            return default
        return value.value

    def get_int(self, key: str) -> int:
        default = int(DEFAULTS.get(key, 0))
        value = self.get(key)
        if value.error is not None:
            return default
        candidate = value.value
        if isinstance(candidate, bool) or not isinstance(candidate, int):
            return default
        return candidate if candidate >= 0 else default

    def get_str(self, key: str) -> str:
        default = str(DEFAULTS.get(key, ""))
        value = self.get(key)
        if value.error is not None or not isinstance(value.value, str):
            return default
        return value.value

    def set_bool(self, key: str, value: bool) -> OperationResult[None]:
        return self.set(key, bool(value))

    def set_int(self, key: str, value: int) -> OperationResult[None]:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return OperationResult.failure(
                "validation_error", "value must be a non-negative integer"
            )
        return self.set(key, value)

    def set_str(self, key: str, value: str) -> OperationResult[None]:
        if not isinstance(value, str) or not value.strip():
            return OperationResult.failure("validation_error", "value must be a string")
        return self.set(key, value)

    # ------------------------------------------------------------ conveniences

    def log_level(self) -> str:
        level = self.get_str(LOG_LEVEL_KEY).upper()
        return level if level in LOG_LEVELS else "INFO"

    def set_log_level(self, level: str) -> OperationResult[None]:
        normalized = level.upper()
        if normalized not in LOG_LEVELS:
            return OperationResult.failure(
                "validation_error", "log level must be DEBUG, INFO, WARNING, ERROR, or CRITICAL"
            )
        return self.set_str(LOG_LEVEL_KEY, normalized)

    def retention_enabled(self) -> bool:
        return self.get_bool(RETENTION_ENABLED_KEY)

    def retention_days(self) -> int:
        days = self.get_int(RETENTION_EVENTS_DAYS_KEY)
        return days if days > 0 else 30

    # ------------------------------------------------------------ scan exclusions

    def scan_exclusions(self) -> tuple[str, ...]:
        stored = self.get(SCAN_EXCLUSIONS_KEY)
        if stored.error is not None or not isinstance(stored.value, list):
            return ()
        try:
            return normalize_exclusions(
                [value for value in stored.value if isinstance(value, str)]
            )
        except ExclusionError:
            return ()

    def set_scan_exclusions(self, patterns: Sequence[str]) -> OperationResult[None]:
        try:
            normalized = normalize_exclusions(patterns)
        except ExclusionError as exc:
            return OperationResult.failure("validation_error", str(exc))
        return self.set(SCAN_EXCLUSIONS_KEY, list(normalized))
