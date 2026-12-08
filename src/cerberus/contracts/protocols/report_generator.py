"""IReportGenerator - export of persisted Cerberus data (Phase 8)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ...domain.enums import ReportFormat
from ..results import OperationResult
from ..types import ReportArtifact, ReportSpec


@runtime_checkable
class IReportGenerator(Protocol):
    def supported_formats(self) -> tuple[ReportFormat, ...]:
        """Formats this build can actually produce (CSV and JSON first)."""
        ...

    def generate(self, spec: ReportSpec) -> OperationResult[ReportArtifact]:
        """Write a report containing only real persisted records.

        Destinations must be validated before writing, and a failed export must not
        leave a truncated file presented as complete.
        """
        ...
