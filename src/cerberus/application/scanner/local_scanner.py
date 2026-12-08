"""Local file/folder scanner implementing IFileScanner (FR-P3-001..FR-P3-010).

The scanner owns traversal, exclusions, streaming hashing, progress, and cancellation.
Detection itself is delegated to an injected :class:`EngineClient`; the concrete engine
adapter lives in ``cerberus.integrations`` and is wired by the composition root.

A permission, hashing, or engine failure is recorded as ``scan_error`` (or an issue),
never as ``clean``.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from ...contracts.results import OperationCancelled, OperationResult
from ...contracts.types import (
    CancellationToken,
    ComponentHealth,
    FileScanFinding,
    ProgressCallback,
    ProgressUpdate,
    ScanIssue,
    ScanOptions,
    ScanReport,
    ScanTarget,
)
from ...domain.entities import FileMetadata, ScanResult
from ...domain.enums import FileVerdict, ScanStatus, ScanType
from .exclusions import is_excluded, normalize_exclusions
from .hashing import sha256_file
from .protocols import EngineClient


def _timestamp(value: float) -> datetime:
    return datetime.fromtimestamp(value, tz=UTC)


class LocalFileScanner:
    """Real traversal + SHA-256 + engine classification for this machine."""

    def __init__(
        self,
        engine: EngineClient,
        *,
        exclusions: Sequence[str] = (),
        chunk_size: int = 1024 * 1024,
    ) -> None:
        self._engine = engine
        self._exclusions = normalize_exclusions(exclusions)
        self._chunk_size = chunk_size

    # ------------------------------------------------------------------ contract

    def engine_name(self) -> str:
        return self._engine.name()

    def health(self) -> ComponentHealth:
        return self._engine.health()

    def inspect(self, file: FileMetadata) -> OperationResult[FileMetadata]:
        path = Path(file.file_path)
        try:
            if not path.is_file():
                return OperationResult.failure(
                    "not_found", f"file does not exist: {file.file_path}"
                )
            stat = path.stat()
            digest = sha256_file(path, chunk_size=self._chunk_size)
        except OSError as exc:
            return OperationResult.failure(
                "scan_error",
                f"could not inspect {file.file_path}",
                detail=str(exc),
            )
        return OperationResult.success(
            replace(
                file,
                file_size=stat.st_size,
                modified_at=_timestamp(stat.st_mtime),
                created_at=_timestamp(stat.st_ctime),
                sha256=digest,
            )
        )

    def scan(
        self,
        target: ScanTarget,
        options: ScanOptions | None = None,
        *,
        progress: ProgressCallback | None = None,
        cancellation: CancellationToken | None = None,
    ) -> OperationResult[ScanReport]:
        resolved = options if options is not None else ScanOptions()
        try:
            exclusions = normalize_exclusions((*self._exclusions, *resolved.exclusions))
        except ValueError as exc:
            return OperationResult.failure("validation_error", str(exc))
        started_at = datetime.now(UTC)

        root = Path(target.path).expanduser()
        if not root.exists():
            return OperationResult.failure(
                "not_found", f"scan target does not exist: {target.path}"
            )
        if target.kind is ScanType.FILE and not root.is_file():
            return OperationResult.failure(
                "invalid_target", f"not a regular file: {target.path}"
            )
        if target.kind is ScanType.FOLDER and not root.is_dir():
            return OperationResult.failure(
                "invalid_target", f"not a folder: {target.path}"
            )
        root = root.resolve() if target.kind is ScanType.FOLDER else root.absolute()

        findings: list[FileScanFinding] = []
        issues: list[ScanIssue] = []
        cancelled = False
        excluded = 0
        skipped = 0

        def emit(update: ProgressUpdate) -> None:
            if progress is not None:
                progress(update)

        try:
            files, excluded, skipped = self._discover(
                root, resolved, exclusions, cancellation, emit, issues
            )
        except OperationCancelled:
            cancelled = True
            files = []

        if not cancelled:
            threats = 0
            errors = 0
            for index, path in enumerate(files, start=1):
                if cancellation is not None and cancellation.is_cancelled:
                    cancelled = True
                    break
                try:
                    stat = path.stat()
                except OSError as exc:
                    issues.append(
                        ScanIssue(
                            str(path),
                            f"cannot read metadata: {exc.strerror or exc}",
                        )
                    )
                    emit(
                        ProgressUpdate(
                            files_discovered=len(files),
                            files_processed=index,
                            current_target=str(path),
                            threats_detected=threats,
                            errors=len(issues) + errors,
                            fraction=index / len(files) if files else 1.0,
                        )
                    )
                    continue
                finding = self._scan_one(path, stat, resolved, cancellation)
                if finding is None:
                    cancelled = True
                    break
                findings.append(finding)
                if finding.verdict in (
                    FileVerdict.KNOWN_MALICIOUS,
                    FileVerdict.SUSPICIOUS,
                ):
                    threats += 1
                if finding.verdict is FileVerdict.SCAN_ERROR:
                    errors += 1
                emit(
                    ProgressUpdate(
                        files_discovered=len(files),
                        files_processed=index,
                        current_target=str(path),
                        threats_detected=threats,
                        errors=errors + len(issues),
                        fraction=index / len(files) if files else 1.0,
                    )
                )

        error_count = len(issues) + sum(
            1 for finding in findings if finding.verdict is FileVerdict.SCAN_ERROR
        )
        threats_total = sum(
            1
            for finding in findings
            if finding.verdict in (FileVerdict.KNOWN_MALICIOUS, FileVerdict.SUSPICIOUS)
        )
        if cancelled:
            status = ScanStatus.CANCELLED
        elif not findings and issues:
            status = ScanStatus.FAILED
        else:
            status = ScanStatus.COMPLETED

        summary = self._summary(
            status=status,
            scanned=len(findings),
            threats=threats_total,
            errors=error_count,
            excluded=excluded,
            skipped=skipped,
        )
        result = ScanResult(
            target_path=str(root),
            scan_type=target.kind,
            started_at=started_at,
            completed_at=datetime.now(UTC),
            status=status,
            files_scanned=len(findings),
            threats_detected=threats_total,
            errors_count=error_count,
            summary=summary,
        )
        return OperationResult.success(
            ScanReport(result=result, findings=tuple(findings), issues=tuple(issues))
        )

    # ----------------------------------------------------------------- traversal

    def _discover(
        self,
        root: Path,
        options: ScanOptions,
        exclusions: tuple[str, ...],
        cancellation: CancellationToken | None,
        emit: ProgressCallback,
        issues: list[ScanIssue],
    ) -> tuple[list[Path], int, int]:
        files: list[Path] = []
        excluded = 0
        skipped = 0

        if root.is_file():
            if is_excluded(root, root.parent, exclusions):
                excluded += 1
            else:
                files.append(root)
            emit(ProgressUpdate(files_discovered=len(files), current_target=str(root)))
            return files, excluded, skipped

        visited: set[Path] = {root.resolve()}
        stack: list[Path] = [root]
        while stack:
            directory = stack.pop()
            if cancellation is not None:
                cancellation.check()
            try:
                with os.scandir(directory) as iterator:
                    entries = sorted(iterator, key=lambda entry: entry.name)
            except OSError as exc:
                issues.append(
                    ScanIssue(
                        str(directory),
                        f"cannot list directory: {exc.strerror or exc}",
                    )
                )
                continue
            for entry in entries:
                if cancellation is not None:
                    cancellation.check()
                path = Path(entry.path)
                if is_excluded(path, root, exclusions):
                    excluded += 1
                    continue
                try:
                    if entry.is_symlink() and not options.follow_symlinks:
                        skipped += 1
                        continue
                    if entry.is_dir(follow_symlinks=options.follow_symlinks):
                        if options.recursive:
                            resolved = path.resolve()
                            if resolved not in visited:
                                visited.add(resolved)
                                stack.append(path)
                        continue
                    if entry.is_file(follow_symlinks=options.follow_symlinks):
                        files.append(path)
                    else:
                        skipped += 1
                except OSError as exc:
                    issues.append(
                        ScanIssue(str(path), f"cannot inspect path: {exc.strerror or exc}")
                    )
            emit(
                ProgressUpdate(
                    files_discovered=len(files),
                    current_target=str(directory),
                )
            )

        files.sort()
        return files, excluded, skipped

    # ---------------------------------------------------------------- one file

    def _scan_one(
        self,
        path: Path,
        stat: os.stat_result,
        options: ScanOptions,
        cancellation: CancellationToken | None,
    ) -> FileScanFinding | None:
        """Scan one file; ``None`` means cancellation was requested."""
        metadata = FileMetadata(
            file_path=str(path),
            file_name=path.name,
            file_size=stat.st_size,
            extension=path.suffix.lower(),
            modified_at=_timestamp(stat.st_mtime),
            created_at=_timestamp(stat.st_ctime),
            scan_status=FileVerdict.CLEAN,
        )

        if (
            options.max_file_size_bytes is not None
            and stat.st_size > options.max_file_size_bytes
        ):
            detail = (
                f"file size {stat.st_size} exceeds the configured limit "
                f"{options.max_file_size_bytes}"
            )
            return FileScanFinding(
                metadata=replace(metadata, scan_status=FileVerdict.SKIPPED, error_detail=detail),
                verdict=FileVerdict.SKIPPED,
                error=detail,
            )

        try:
            digest = sha256_file(
                path,
                chunk_size=self._chunk_size,
                cancellation=cancellation,
            )
        except OperationCancelled:
            return None
        except OSError as exc:
            detail = f"cannot read file: {exc.strerror or exc}"
            return FileScanFinding(
                metadata=replace(
                    metadata, scan_status=FileVerdict.SCAN_ERROR, error_detail=detail
                ),
                verdict=FileVerdict.SCAN_ERROR,
                error=detail,
            )

        try:
            detection = self._engine.scan_file(path)
        except Exception as exc:
            detail = f"the detection engine failed: {exc}"
            return FileScanFinding(
                metadata=replace(
                    metadata, scan_status=FileVerdict.SCAN_ERROR, error_detail=detail
                ),
                verdict=FileVerdict.SCAN_ERROR,
                error=detail,
            )
        metadata = replace(
            metadata,
            sha256=digest,
            scan_status=detection.verdict,
            detection_name=detection.detection_name,
            detection_source=detection.detection_source,
            error_detail=detection.error,
        )
        return FileScanFinding(
            metadata=metadata,
            verdict=detection.verdict,
            detection_name=detection.detection_name,
            detection_source=detection.detection_source,
            error=detection.error,
        )

    # ------------------------------------------------------------------ summary

    @staticmethod
    def _summary(
        *,
        status: ScanStatus,
        scanned: int,
        threats: int,
        errors: int,
        excluded: int,
        skipped: int,
    ) -> str:
        parts = [f"{scanned} files scanned", f"{threats} threats", f"{errors} errors"]
        if excluded:
            parts.append(f"{excluded} excluded")
        if skipped:
            parts.append(f"{skipped} skipped")
        text = ", ".join(parts)
        if status is ScanStatus.CANCELLED:
            return f"Scan cancelled: {text}"
        if status is ScanStatus.FAILED:
            return f"Scan failed: {text}"
        return text
