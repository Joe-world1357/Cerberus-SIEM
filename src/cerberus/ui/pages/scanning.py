"""File scanning page: real scans, progress, cancellation, and history (Phase 3).

The page starts :class:`cerberus.application.scanning.ScanService` on a worker thread.
It never reads files, hashes, or spawns processes itself; the engine adapter lives in
``cerberus.integrations`` and is reached only through the application service.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QWidget,
)

from ...application.container import ApplicationContext
from ...application.scanning import ScanService
from ...contracts.results import OperationResult
from ...contracts.types import (
    CancellationToken,
    PageRequest,
    ProgressUpdate,
    ScanOptions,
    ScanReport,
    ScanTarget,
)
from ...domain.entities import FileMetadata
from ...domain.enums import HealthStatus, ScanType
from ..components.buttons import primary_button, secondary_button
from ..components.dropzone import DropZone
from ..components.layout import Card, Divider
from ..components.states import PageState
from ..components.tables import DataTable
from ..formatting import format_timestamp, scan_status_label
from ..theme.tokens import SPACING
from .base import BasePage

LOGGER = logging.getLogger("cerberus.ui.scanning")


class _ScanWorker(QObject):
    """Runs one scan in a worker thread and reports progress and completion."""

    progress = Signal(object)
    finished = Signal(object)

    def __init__(
        self,
        service: ScanService,
        target: ScanTarget,
        options: ScanOptions,
        token: CancellationToken,
    ) -> None:
        super().__init__()
        self._service = service
        self._target = target
        self._options = options
        self._token = token

    @Slot()
    def run(self) -> None:
        try:
            result = self._service.run(
                self._target,
                self._options,
                progress=self._emit_progress,
                cancellation=self._token,
            )
        except Exception as exc:
            LOGGER.exception("scan worker failed", exc_info=exc)
            result = OperationResult.failure(
                "unexpected_error", f"the scan worker failed: {exc}"
            )
        self.finished.emit(result)

    def _emit_progress(self, update: ProgressUpdate) -> None:
        self.progress.emit(update)


def _format_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


class ScanningPage(BasePage):
    page_key = "scanning"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        context: ApplicationContext | None = None,
    ) -> None:
        super().__init__(
            "File Scanning",
            "Manual file and folder scans with SHA-256 metadata and the approved "
            "ClamAV engine. Results are persisted to the local database.",
            parent,
            context=context,
        )
        self._thread: QThread | None = None
        self._worker: _ScanWorker | None = None
        self._token: CancellationToken | None = None
        self._scan_ids: list[str] = []

        columns = QHBoxLayout()
        columns.setSpacing(SPACING["lg"])
        columns.addWidget(self._build_target_card(), 3)
        columns.addWidget(self._build_progress_card(), 2)
        self.add_layout(columns)

        self.history = DataTable(
            ("Scan", "Target", "Status", "Started", "Files", "Threats", "Errors"),
            empty_title="No scan history",
            empty_message="No scan has been recorded in the local database.",
        )
        self.history.table.itemSelectionChanged.connect(self._on_history_selection)
        self.state_view = self.make_state(
            self.history,
            state=PageState.EMPTY,
            title="No scan history",
            message="No scan has been recorded in the local database.",
        )
        self.body.setSpacing(SPACING["md"])
        self.add_widget(self._build_files_card())

        self.refresh()

    # ---------------------------------------------------------------------- cards

    def _build_target_card(self) -> Card:
        card = Card("Scan target", "Files and folders on this machine")

        self.drop_zone = DropZone()
        self.drop_zone.pathDropped.connect(self._set_path)
        card.add_widget(self.drop_zone)

        grid = QGridLayout()
        grid.setHorizontalSpacing(SPACING["sm"])
        grid.setVerticalSpacing(SPACING["xs"])

        kind_label = QLabel("TARGET TYPE")
        kind_label.setObjectName("FieldLabel")
        self.kind_combo = QComboBox()
        self.kind_combo.addItems(["File", "Folder"])
        self.kind_combo.currentTextChanged.connect(lambda _text: self._sync_start_button())

        path_label = QLabel("PATH")
        path_label.setObjectName("FieldLabel")
        self.path_input = QLineEdit()
        self.path_input.setPlaceholderText("Choose or drop a file or folder")
        self.path_input.setClearButtonEnabled(True)
        self.path_input.textChanged.connect(lambda _text: self._sync_start_button())

        self.browse_button = secondary_button("Browse\u2026")
        self.browse_button.clicked.connect(self._browse)

        self.scan_button = primary_button("Start scan", enabled=False)
        self.scan_button.clicked.connect(self._start_scan)

        grid.addWidget(kind_label, 0, 0)
        grid.addWidget(path_label, 0, 1)
        grid.addWidget(self.kind_combo, 1, 0)
        grid.addWidget(self.path_input, 1, 1)
        grid.addWidget(self.browse_button, 1, 2)
        grid.addWidget(self.scan_button, 1, 3)
        grid.setColumnStretch(1, 1)
        card.add_layout(grid)

        self.recursive_checkbox = QCheckBox("Include subfolders")
        self.recursive_checkbox.setChecked(True)
        card.add_widget(self.recursive_checkbox)

        exclusions_label = QLabel("EXCLUSIONS")
        exclusions_label.setObjectName("FieldLabel")
        card.add_widget(exclusions_label)
        self.exclusions_input = QLineEdit()
        self.exclusions_input.setPlaceholderText(
            "Comma-separated globs, e.g. node_modules, *.tmp, /home/me/private"
        )
        self.exclusions_input.editingFinished.connect(self._save_exclusions)
        card.add_widget(self.exclusions_input)
        self.exclusions_status = QLabel()
        self.exclusions_status.setObjectName("CardBodyDim")
        self.exclusions_status.setWordWrap(True)
        card.add_widget(self.exclusions_status)
        self._load_exclusions()
        return card

    def _build_progress_card(self) -> Card:
        card = Card("Scan progress", "Live counters from the running scan")

        self.engine_label = QLabel()
        self.engine_label.setObjectName("FieldLabel")
        self.engine_detail = QLabel()
        self.engine_detail.setObjectName("CardBodyDim")
        self.engine_detail.setWordWrap(True)
        card.add_widget(self.engine_label)
        card.add_widget(self.engine_detail)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("BusyBar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        card.add_widget(self.progress_bar)

        self.progress_counts = QLabel("Discovered 0 \u00b7 Processed 0 \u00b7 Threats 0 \u00b7 Errors 0")
        self.progress_counts.setObjectName("MonoValue")
        card.add_widget(self.progress_counts)

        self.current_target = QLabel("No scan is running.")
        self.current_target.setObjectName("CardBodyDim")
        self.current_target.setWordWrap(True)
        card.add_widget(self.current_target)

        row = QHBoxLayout()
        self.cancel_button = secondary_button(
            "Cancel scan", enabled=False, tooltip="No scan is running"
        )
        self.cancel_button.clicked.connect(self._cancel_scan)
        row.addWidget(self.cancel_button)
        row.addStretch(1)
        card.add_layout(row)

        card.add_widget(Divider())
        self.scan_status = QLabel(
            "A permission, hashing, or engine failure is recorded as a scan error, "
            "never as a clean verdict."
        )
        self.scan_status.setObjectName("CardBody")
        self.scan_status.setWordWrap(True)
        card.add_widget(self.scan_status)
        return card

    def _build_files_card(self) -> Card:
        card = Card("Files in selected scan", "Per-file metadata and verdicts")
        self.files_table = DataTable(
            ("File", "Verdict", "Size", "SHA-256", "Detection"),
            empty_title="No file results",
            empty_message="Select a scan with recorded file results.",
        )
        card.add_widget(self.files_table)
        return card

    # ------------------------------------------------------------------- actions

    def _browse(self) -> None:
        if self.kind_combo.currentText() == "Folder":
            selected = QFileDialog.getExistingDirectory(self, "Choose a folder")
        else:
            selected, _ = QFileDialog.getOpenFileName(self, "Choose a file")
        if selected:
            self._set_path(selected)

    def _set_path(self, path: str) -> None:
        self.path_input.setText(path)
        self.path_input.setCursorPosition(0)

    def _scan_service(self) -> ScanService | None:
        return None if self.context is None else self.context.scan_service

    @property
    def is_scanning(self) -> bool:
        return self._thread is not None

    def _sync_start_button(self) -> None:
        if self._thread is not None:
            self.scan_button.setEnabled(False)
            self.scan_button.setToolTip("A scan is already running")
            return
        if not self.path_input.text().strip():
            self.scan_button.setEnabled(False)
            self.scan_button.setToolTip("Choose a file or folder first")
            return
        service = self._scan_service()
        if service is None:
            self.scan_button.setEnabled(False)
            self.scan_button.setToolTip("The scanner is unavailable")
            return
        health = service.health()
        if health.status is not HealthStatus.HEALTHY:
            self.scan_button.setEnabled(False)
            self.scan_button.setToolTip(
                health.detail or f"The {service.engine_name()} engine is unavailable"
            )
            return
        self.scan_button.setEnabled(True)
        self.scan_button.setToolTip(f"Scan with {service.engine_name()}")

    def _start_scan(self) -> None:
        if self._thread is not None:
            return
        service = self._scan_service()
        if service is None:
            self.scan_status.setText("The scanner is unavailable in this session.")
            return
        path = self.path_input.text().strip()
        if not path:
            self.scan_status.setText("Choose a file or folder first.")
            return
        health = service.health()
        if health.status is not HealthStatus.HEALTHY:
            self.scan_status.setText(
                health.detail or f"The {service.engine_name()} engine is unavailable."
            )
            return
        kind = ScanType.FOLDER if self.kind_combo.currentText() == "Folder" else ScanType.FILE
        try:
            target = ScanTarget(path=path, kind=kind)
            options = ScanOptions(recursive=self.recursive_checkbox.isChecked())
        except ValueError as exc:
            self.scan_status.setText(str(exc))
            return

        self._token = CancellationToken()
        self._worker = _ScanWorker(service, target, options, self._token)
        thread = QThread(self)
        self._worker.moveToThread(thread)
        thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_scan_finished)
        self._worker.finished.connect(thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        thread.finished.connect(self._on_thread_finished)
        thread.finished.connect(thread.deleteLater)

        self._thread = thread
        self.progress_bar.setRange(0, 0)
        self.progress_counts.setText(
            "Discovered 0 \u00b7 Processed 0 \u00b7 Threats 0 \u00b7 Errors 0"
        )
        self.current_target.setText(f"Starting scan of {path}")
        self.scan_status.setText("Scan running\u2026")
        self.cancel_button.setEnabled(True)
        self.cancel_button.setToolTip("Stop the scan after the current file")
        self.exclusions_input.setEnabled(False)
        self.kind_combo.setEnabled(False)
        self.browse_button.setEnabled(False)
        self.drop_zone.setEnabled(False)
        self._sync_start_button()
        thread.start()

    def _cancel_scan(self) -> None:
        if self._token is None:
            return
        self._token.cancel()
        self.cancel_button.setEnabled(False)
        self.scan_status.setText(
            "Cancellation requested; the scan stops after the current file."
        )

    # ------------------------------------------------------------------ progress

    def _on_progress(self, update: ProgressUpdate) -> None:
        if update.fraction is None:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(int(update.fraction * 100))
        self.progress_counts.setText(
            f"Discovered {update.files_discovered} \u00b7 Processed "
            f"{update.files_processed} \u00b7 Threats {update.threats_detected} "
            f"\u00b7 Errors {update.errors}"
        )
        if update.current_target:
            self.current_target.setText(update.current_target)

    def _on_scan_finished(self, result: OperationResult[ScanReport]) -> None:
        self.progress_bar.setRange(0, 100)
        if result.error is not None:
            self.progress_bar.setValue(0)
            self.scan_status.setText(f"Scan failed: {result.error.message}")
            self.current_target.setText("No scan is running.")
        else:
            report = result.unwrap()
            self.progress_bar.setValue(100)
            summary = report.result.summary or "Scan complete."
            self.scan_status.setText(summary)
            self.current_target.setText(
                f"Finished: {report.result.files_scanned} files, "
                f"{report.result.threats_detected} threats, "
                f"{report.result.errors_count} errors."
            )
        self.cancel_button.setEnabled(False)
        self.cancel_button.setToolTip("No scan is running")
        self.exclusions_input.setEnabled(True)
        self.kind_combo.setEnabled(True)
        self.browse_button.setEnabled(True)
        self.drop_zone.setEnabled(True)

    def _on_thread_finished(self) -> None:
        self._thread = None
        self._worker = None
        self._token = None
        self._sync_start_button()
        self.refresh()

    # ----------------------------------------------------------------- exclusions

    def _load_exclusions(self) -> None:
        config = None if self.context is None else self.context.config
        patterns = () if config is None else config.scan_exclusions()
        self.exclusions_input.setText(", ".join(patterns))
        self._set_exclusion_status(patterns)

    def _save_exclusions(self) -> None:
        config = None if self.context is None else self.context.config
        if config is None:
            return
        raw = self.exclusions_input.text()
        parts = tuple(part.strip() for part in raw.replace(";", ",").split(","))
        result = config.set_scan_exclusions(parts)
        if result.error is not None:
            self.exclusions_status.setText(f"Exclusions not saved: {result.error.message}")
            return
        patterns = config.scan_exclusions()
        self.exclusions_input.setText(", ".join(patterns))
        self._set_exclusion_status(patterns)

    def _set_exclusion_status(self, patterns: Sequence[str]) -> None:
        if not patterns:
            self.exclusions_status.setText("No exclusions configured.")
        elif len(patterns) == 1:
            self.exclusions_status.setText(f"1 exclusion active: {patterns[0]}")
        else:
            self.exclusions_status.setText(
                f"{len(patterns)} exclusions active: {', '.join(patterns)}"
            )

    # ------------------------------------------------------------------- history

    def refresh(self) -> None:
        services = self.services
        if services is None:
            self.history.clear()
            self._scan_ids = []
            self.state_view.show_error(
                "Local database unavailable",
                self.context_error or "The local database is not available.",
            )
            self._sync_start_button()
            return

        result = services.scans(page=PageRequest(limit=200))
        if result.error is not None:
            self.history.clear()
            self._scan_ids = []
            self.state_view.show_error("Could not read scan history", result.error.message)
            self._sync_start_button()
            return

        scans = result.unwrap().items
        self._scan_ids = [scan.id for scan in scans]
        rows = [
            (
                scan.id[:8],
                scan.target_path,
                scan_status_label(scan.status),
                format_timestamp(scan.started_at),
                str(scan.files_scanned),
                str(scan.threats_detected),
                str(scan.errors_count),
            )
            for scan in scans
        ]
        self.history.set_rows(rows)
        if rows:
            self.state_view.set_state(PageState.SUCCESS)
            self.history.table.selectRow(0)
        else:
            self.state_view.show_empty(
                "No scan history",
                "No scan has been recorded in the local database.",
            )
            self.files_table.clear()
        self._sync_start_button()

    def _on_history_selection(self) -> None:
        row = self.history.table.currentRow()
        if 0 <= row < len(self._scan_ids):
            self._load_files(self._scan_ids[row])

    def _load_files(self, scan_id: str) -> None:
        services = self.services
        if services is None:
            self.files_table.clear()
            return
        result = services.scan_files(scan_id)
        if result.error is not None:
            self.files_table.set_empty_message(
                "Could not read file results", result.error.message
            )
            self.files_table.clear()
            return
        files: tuple[FileMetadata, ...] = result.unwrap()
        rows = [
            (
                item.file_path,
                item.scan_status.value.replace("_", " ").title(),
                _format_size(item.file_size),
                item.sha256 or "\u2014",
                item.detection_name or item.error_detail or "\u2014",
            )
            for item in files
        ]
        self.files_table.set_rows(rows)

    # ------------------------------------------------------------------- lifecycle

    def shutdown(self) -> None:
        """Cancel and wait for a running scan before the window is destroyed."""
        if self._token is not None:
            self._token.cancel()
        thread = self._thread
        if thread is not None:
            thread.quit()
            thread.wait(5000)
