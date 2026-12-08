"""IEventCollector - platform-isolated host event collection (FR-P4-001)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..results import OperationResult
from ..types import CancellationToken, ComponentHealth, EventBatch, EventCollectionQuery


@runtime_checkable
class IEventCollector(Protocol):
    def collector_name(self) -> str:
        """Stable identifier such as ``linux-journald`` or ``windows-eventlog``."""
        ...

    def health(self) -> ComponentHealth:
        """Expose collector status, last success, and missing permissions (FR-P4-010)."""
        ...

    def collect(
        self,
        query: EventCollectionQuery,
        *,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[EventBatch]:
        """Collect normalized events, preserving provenance and a resumable cursor.

        A partial read must return ``collection_status=PARTIAL`` and never silently
        drop events. Unsupported or unreadable sources are failures, not empty batches.
        """
        ...
