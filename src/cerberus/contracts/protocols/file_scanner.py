"""IFileScanner - the only boundary the UI/business layers use for file detection.

The concrete engine (ClamAV or another approved engine) is selected in Phase 3. This
contract is deliberately engine-agnostic and must never report a scan error as clean.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ...domain.entities import FileMetadata
from ..results import OperationResult
from ..types import (
    CancellationToken,
    ComponentHealth,
    ProgressCallback,
    ScanOptions,
    ScanReport,
    ScanTarget,
)


@runtime_checkable
class IFileScanner(Protocol):
    def engine_name(self) -> str:
        """Human-readable identifier of the approved detection engine."""
        ...

    def health(self) -> ComponentHealth:
        """Report engine availability, version, and signature freshness."""
        ...

    def scan(
        self,
        target: ScanTarget,
        options: ScanOptions | None = None,
        *,
        progress: ProgressCallback | None = None,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[ScanReport]:
        """Scan a file or folder and return per-file findings plus a summary.

        Implementations must:
        - stream SHA-256 for large files;
        - classify each file using FR-P3-006;
        - emit progress without blocking the caller's UI thread;
        - stop safely and return a cancelled result when the token fires.
        """
        ...

    def inspect(self, file: FileMetadata) -> OperationResult[FileMetadata]:
        """Re-read metadata and hash for an already discovered file."""
        ...
