"""IQuarantineManager - user-confirmed, integrity-verified response actions."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ...domain.entities import FileMetadata, QuarantineRecord
from ...domain.enums import QuarantineStatus
from ..results import OperationResult
from ..types import (
    IntegrityCheck,
    Page,
    PageRequest,
    QuarantineEligibility,
    QuarantineRequest,
    RestoreRequest,
)


@runtime_checkable
class IQuarantineManager(Protocol):
    def assess(self, file: FileMetadata) -> OperationResult[QuarantineEligibility]:
        """Decide whether a file may be quarantined under the documented rules."""
        ...

    def quarantine(self, request: QuarantineRequest) -> OperationResult[QuarantineRecord]:
        """Isolate a confirmed target after identity and integrity verification.

        The implementation must reject unconfirmed requests, never overwrite an
        existing stored object, and report partial or failed operations explicitly.
        """
        ...

    def restore(self, request: RestoreRequest) -> OperationResult[QuarantineRecord]:
        """Restore a quarantined file after confirmation and hash verification."""
        ...

    def verify(self, record_id: str) -> OperationResult[IntegrityCheck]:
        """Recompute the stored hash and compare it with the recorded hash."""
        ...

    def list_records(
        self,
        page: PageRequest,
        *,
        status: QuarantineStatus | None = None,
    ) -> OperationResult[Page[QuarantineRecord]]:
        """List quarantine history, optionally filtered by operation status."""
        ...
