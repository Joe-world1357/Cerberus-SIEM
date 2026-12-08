"""ILogParser - validated parsing of imported log formats (FR-P4-007)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..results import OperationResult
from ..types import CancellationToken, ParseOutcome, ParseRequest


@runtime_checkable
class ILogParser(Protocol):
    def parser_id(self) -> str:
        """Stable parser identifier persisted with provenance."""
        ...

    def supported_formats(self) -> tuple[str, ...]:
        """Explicit allowlist of format identifiers this parser accepts."""
        ...

    def parse(
        self,
        request: ParseRequest,
        *,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[ParseOutcome]:
        """Parse a source into normalized events and a processing summary.

        Malformed records are rejected with structured parser errors and must not
        abort the remaining file. Raw records are preserved where permitted.
        """
        ...
