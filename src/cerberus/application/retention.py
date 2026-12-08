"""Configurable, opt-in data retention (FR-P2-007).

The retention policy itself is an open decision (ADR-013). The mechanism is implemented
but automatic deletion is never scheduled: a purge only runs when retention is enabled in
configuration *and* the caller passes an explicit confirmation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from ..contracts.results import OperationResult
from .config import RETENTION_EVENTS_DAYS_KEY, ConfigService
from .ports import Store


@dataclass(frozen=True, slots=True)
class RetentionPreview:
    days: int
    events_older_than_cutoff: int
    enabled: bool


class RetentionService:
    def __init__(self, store: Store, config: ConfigService, *, now: datetime | None = None) -> None:
        self._store = store
        self._config = config
        self._now = now

    def _current_time(self) -> datetime:
        return self._now if self._now is not None else datetime.now(UTC)

    def preview(self) -> OperationResult[RetentionPreview]:
        days = self._config.get_int(RETENTION_EVENTS_DAYS_KEY)
        cutoff = self._current_time() - timedelta(days=days)
        result = self._store.count_events_before(cutoff)
        if result.error is not None:
            return OperationResult.failure(
                result.error.code, result.error.message, detail=result.error.detail
            )
        return OperationResult.success(
            RetentionPreview(
                days=days,
                events_older_than_cutoff=result.unwrap(),
                enabled=self._config.retention_enabled(),
            )
        )

    def purge(self, *, confirm: bool = False) -> OperationResult[int]:
        if not confirm:
            return OperationResult.failure(
                "confirmation_required", "retention purge requires explicit confirmation"
            )
        if not self._config.retention_enabled():
            return OperationResult.failure(
                "retention_disabled",
                "retention is disabled; nothing was deleted",
            )
        days = self._config.get_int(RETENTION_EVENTS_DAYS_KEY)
        if days <= 0:
            return OperationResult.failure(
                "invalid_retention", "retention window must be at least one day"
            )
        cutoff = self._current_time() - timedelta(days=days)
        return self._store.purge_events_before(cutoff)
