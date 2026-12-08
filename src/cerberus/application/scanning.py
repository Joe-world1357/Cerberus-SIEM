"""Scan orchestration: run the scanner and persist its history (FR-P3-008).

The UI starts this service on a worker thread. A running scan row is written first, so
per-file findings have a valid ``scan_id``; the row is then finalised as completed,
failed, or cancelled. Interrupted rows from a previous process are marked failed at
startup instead of staying ``running`` forever.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from ..contracts.protocols.file_scanner import IFileScanner
from ..contracts.results import OperationResult
from ..contracts.types import (
    CancellationToken,
    ComponentHealth,
    PageRequest,
    ProgressCallback,
    ScanOptions,
    ScanReport,
    ScanTarget,
)
from ..domain.entities import ScanResult
from ..domain.enums import ScanStatus
from .ports import Store

ExclusionProvider = Callable[[], tuple[str, ...]]


class ScanService:
    """Coordinates the engine-backed scanner with scan history persistence."""

    def __init__(
        self,
        store: Store,
        scanner: IFileScanner,
        *,
        exclusions: ExclusionProvider | None = None,
    ) -> None:
        self._store = store
        self._scanner = scanner
        self._exclusions = exclusions

    # ------------------------------------------------------------------ status

    def engine_name(self) -> str:
        return self._scanner.engine_name()

    def health(self) -> ComponentHealth:
        return self._scanner.health()

    def configured_exclusions(self) -> tuple[str, ...]:
        return self._exclusions() if self._exclusions is not None else ()

    # --------------------------------------------------------------------- run

    def run(
        self,
        target: ScanTarget,
        options: ScanOptions | None = None,
        *,
        progress: ProgressCallback | None = None,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[ScanReport]:
        """Scan *target*, persist the outcome, and return the final report."""
        merged: ScanOptions
        configured = self.configured_exclusions()
        if options is None:
            merged = ScanOptions(exclusions=configured)
        else:
            merged = replace(
                options,
                exclusions=tuple(options.exclusions) + configured,
            )

        started = ScanResult(
            target_path=target.path,
            scan_type=target.kind,
            started_at=datetime.now(UTC),
            status=ScanStatus.RUNNING,
            summary="Scan in progress",
        )
        added = self._store.add_scan(started)
        if added.error is not None:
            return OperationResult.failure(
                added.error.code, added.error.message, detail=added.error.detail
            )
        running = added.unwrap()

        try:
            outcome = self._scanner.scan(
                target,
                merged,
                progress=progress,
                cancellation=cancellation,
            )
        except Exception as exc:
            failed = replace(
                running,
                status=ScanStatus.FAILED,
                completed_at=datetime.now(UTC),
                summary=f"Scan failed unexpectedly: {exc}",
            )
            self._store.update_scan(failed)
            return OperationResult.failure(
                "scan_failed", f"the scan failed unexpectedly: {exc}"
            )
        if outcome.error is not None:
            failed = replace(
                running,
                status=ScanStatus.FAILED,
                completed_at=datetime.now(UTC),
                summary=f"Scan failed: {outcome.error.message}",
            )
            self._store.update_scan(failed)
            return OperationResult.failure(
                outcome.error.code,
                outcome.error.message,
                detail=outcome.error.detail,
            )

        report = outcome.unwrap()
        findings = tuple(
            replace(finding, metadata=replace(finding.metadata, scan_id=running.id))
            for finding in report.findings
        )

        unsaved = 0
        first_error: str | None = None
        for finding in findings:
            saved = self._store.add_file(finding.metadata)
            if saved.error is not None:
                unsaved += 1
                if first_error is None:
                    first_error = saved.error.message

        summary = report.result.summary or ""
        if unsaved:
            summary = f"{summary} ({unsaved} file results could not be saved)".strip()
        final = replace(
            report.result,
            id=running.id,
            summary=summary or None,
        )
        updated = self._store.update_scan(final)
        if updated.error is not None:
            return OperationResult.failure(
                updated.error.code, updated.error.message, detail=updated.error.detail
            )

        if unsaved:
            return OperationResult.failure(
                "persistence_error",
                f"{unsaved} file results could not be saved",
                detail=first_error,
            )
        return OperationResult.success(
            ScanReport(result=final, findings=findings, issues=report.issues)
        )

    # ----------------------------------------------------------------- recovery

    def recover_interrupted(self) -> OperationResult[int]:
        """Mark scans left running by a previous process as failed."""
        found = self._store.search_scans(
            (ScanStatus.RUNNING,), PageRequest(limit=1000)
        )
        if found.error is not None:
            return OperationResult.failure(
                found.error.code, found.error.message, detail=found.error.detail
            )
        recovered = 0
        for scan in found.unwrap().items:
            updated = self._store.update_scan(
                replace(
                    scan,
                    status=ScanStatus.FAILED,
                    completed_at=max(datetime.now(UTC), scan.started_at),
                    summary="Interrupted by application exit",
                )
            )
            if updated.error is None:
                recovered += 1
        return OperationResult.success(recovered)
