"""Log analysis page layout (Phase 1 scaffold; ingestion in Phase 4)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from ...application.container import ApplicationContext
from ..components.buttons import primary_button, secondary_button
from ..components.layout import Card
from ..components.metrics import UNAVAILABLE, MetricTile
from ..components.tables import DataTable
from ..theme.tokens import SPACING
from .base import BasePage


class LogAnalysisPage(BasePage):
    page_key = "log_analysis"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        context: ApplicationContext | None = None,
    ) -> None:
        super().__init__(
            "Log Analysis",
            "Import supported log files and review parsing results.",
            parent,
            context=context,
        )
        self.add_banner(
            "Log ingestion is not implemented. Phase 4 approves the supported formats, "
            "adds strict parsing, and reports rejected records instead of dropping them.",
            "warning",
        )

        metrics = QHBoxLayout()
        metrics.setSpacing(SPACING["md"])
        self.imports_metric = MetricTile(
            "Imported files", UNAVAILABLE, "Ingestion starts in Phase 4"
        )
        self.parsed_metric = MetricTile(
            "Parsed records", UNAVAILABLE, "No parser is connected"
        )
        self.rejected_metric = MetricTile(
            "Rejected records", UNAVAILABLE, "Nothing has been parsed", accent="danger"
        )
        for tile in (self.imports_metric, self.parsed_metric, self.rejected_metric):
            metrics.addWidget(tile, 1)
        self.add_layout(metrics)

        self.add_widget(self._build_import_card())

        self.table = DataTable(
            ("File", "Format", "Received", "Parsed", "Rejected", "Imported at"),
            empty_title="No imported logs",
            empty_message="No log file has been imported.",
        )
        self.state_view = self.make_state(
            self.table,
            title="No imported logs",
            message=(
                "No supported format is approved yet, so no import can run. The "
                "processing summary appears here once Phase 4 is approved."
            ),
        )
        self.body.setSpacing(SPACING["md"])

    def _build_import_card(self) -> Card:
        card = Card("Import log file", "Format allowlist is approved in Phase 4")

        grid = QGridLayout()
        grid.setHorizontalSpacing(SPACING["sm"])
        grid.setVerticalSpacing(SPACING["xs"])

        format_label = QLabel("FORMAT")
        format_label.setObjectName("FieldLabel")
        self.format_combo = QComboBox()
        self.format_combo.addItem("No formats approved")
        self.format_combo.setEnabled(False)
        self.format_combo.setToolTip("Log formats are selected in Phase 4")

        path_label = QLabel("FILE")
        path_label.setObjectName("FieldLabel")
        self.path_input = QLineEdit()
        self.path_input.setPlaceholderText("No file selected")
        self.path_input.setEnabled(False)

        self.choose_button = secondary_button(
            "Choose file\u2026",
            enabled=False,
            tooltip="Import is disabled until the Phase 4 parser exists",
        )
        self.import_button = primary_button(
            "Import",
            enabled=False,
            tooltip="Import is disabled until the Phase 4 parser exists",
        )

        grid.addWidget(format_label, 0, 0)
        grid.addWidget(path_label, 0, 1)
        grid.addWidget(self.format_combo, 1, 0)
        grid.addWidget(self.path_input, 1, 1)
        grid.addWidget(self.choose_button, 1, 2)
        grid.addWidget(self.import_button, 1, 3)
        grid.setColumnStretch(1, 1)
        card.add_layout(grid)
        return card
