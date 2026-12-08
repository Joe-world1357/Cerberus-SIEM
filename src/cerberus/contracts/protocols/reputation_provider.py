"""IReputationProvider - optional online hash reputation (NFR-004).

This integration is disabled by default and is never required for core detection.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..results import OperationResult
from ..types import CancellationToken, ReputationResult


@runtime_checkable
class IReputationProvider(Protocol):
    def provider_name(self) -> str:
        """Stable provider identifier shown in settings and findings."""
        ...

    def is_enabled(self) -> bool:
        """True only when the user has explicitly enabled this integration."""
        ...

    def lookup(
        self,
        sha256: str,
        *,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[ReputationResult]:
        """Look up a SHA-256 hash without uploading file contents."""
        ...
