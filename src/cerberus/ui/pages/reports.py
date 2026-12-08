"""Reports page layout (Phase 1 scaffold; export in Phase 8)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from ...application.container import ApplicationContext
from ...domain.enums import ReportSection
from ..components.buttons import primary_button, secondary_button
from ..components.layout import Card, Divider
from ..components.metrics import MetricTile
from ..components.tables import DataTable
from ..theme.tokens import SPACING
from .base import BasePage


class ReportsPage(BasePage):
    page_key = "reports"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        context: ApplicationContext | None = None,
    ) -> None:
        super().__init__(
            "Reports",
            "Export persisted security records as CSV or JSON.",
            parent,
            context=context,
        )
        self.banner = self.add_banner(
            "Record counts below come from the local database. CSV/JSON export is "
            "disabled until the Phase 8 reporting workflow exists; no sample rows are "
            "ever produced.",
            "info",
        )

        self.add_widget(self._build_counts_card())
        self.add_widget(self._build_export_card())

        self.table = DataTable(
            ("Report", "Format", "Records", "Created", "Destination"),
            empty_title="No reports",
            empty_message="No report has been generated.",
        )
        self.state_view = self.make_state(
            self.table,
            title="No reports",
            message=(
                "No export has run. Generated reports will be listed here once Phase 8 "
                "is approved."
            ),
        )
        self.body.setSpacing(SPACING["md"])

        self.refresh()

    def _build_counts_card(self) -> Card:
        card = Card("Available records", "Persisted rows eligible for a future export")
        self.count_tiles: dict[str, MetricTile] = {}
        row = QGridLayout()
        row.setSpacing(SPACING["md"])
        for column, (key, label) in enumerate(
            (
                ("scans", "Scans"),
                ("alerts", "Alerts"),
                ("events", "Events"),
                ("investigations", "Investigations"),
                ("quarantine", "Quarantine"),
            )
        ):
            tile = MetricTile(label, "\u2014", "Not loaded")
            self.count_tiles[key] = tile
            row.addWidget(tile, 0, column)
            row.setColumnStretch(column, 1)
        card.add_layout(row)
        card.add_widget(Divider())
        note = QLabel(
            "Reporting will only export records that exist in these tables."
        )
        note.setObjectName("CardBodyDim")
        note.setWordWrap(True)
        card.add_widget(note)
        return card

    def _build_export_card(self) -> Card:
        card = Card("New report", "Only persisted records can be exported")

        grid = QGridLayout()
        grid.setHorizontalSpacing(SPACING["sm"])
        grid.setVerticalSpacing(SPACING["xs"])

        format_label = QLabel("FORMAT")
        format_label.setObjectName("FieldLabel")
        self.format_combo = QComboBox()
        self.format_combo.addItems(["CSV", "JSON"])
        self.format_combo.setEnabled(False)

        destination_label = QLabel("DESTINATION")
        destination_label.setObjectName("FieldLabel")
        self.destination = QLineEdit()
        self.destination.setPlaceholderText("Choose a destination file")
        self.destination.setEnabled(False)

        self.browse_button = secondary_button(
            "Browse\u2026",
            enabled=False,
            tooltip="Export arrives in Phase 8",
        )

        self.export_button = primary_button(
            "Generate report",
            enabled=False,
            tooltip="Export arrives in Phase 8",
        )

        grid.addWidget(format_label, 0, 0)
        grid.addWidget(destination_label, 0, 1)
        grid.addWidget(self.format_combo, 1, 0)
        grid.addWidget(self.destination, 1, 1)
        grid.addWidget(self.browse_button, 1, 2)
        grid.addWidget(self.export_button, 1, 3)
        grid.setColumnStretch(1, 1)
        card.add_layout(grid)

        sections_label = QLabel("SECTIONS")
        sections_label.setObjectName("FieldLabel")
        card.add_widget(sections_label)

        sections = QGridLayout()
        sections.setHorizontalSpacing(SPACING["lg"])
        sections.setVerticalSpacing(SPACING["xs"])
        self.section_boxes: dict[ReportSection, QCheckBox] = {}
        for index, section in enumerate(ReportSection):
            box = QCheckBox(section.value.replace("_", " ").title())
            box.setChecked(section in (ReportSection.SCANS, ReportSection.ALERTS))
            box.setEnabled(False)
            self.section_boxes[section] = box
            sections.addWidget(box, index // 3, index % 3)
        card.add_layout(sections)
        return card

    def refresh(self) -> None:
        services = self.services
        if services is None:
            for tile in self.count_tiles.values():
                tile.set_value("\u2014", "Database unavailable")
            return
        result = services.counts()
        if result.error is not None:
            for tile in self.count_tiles.values():
                tile.set_value("\u2014", "Read failed")
            return
        counts = result.unwrap()
        for key, tile in self.count_tiles.items():
            if key == "investigations":
                investigations = services.investigations()
                value = (
                    0
                    if investigations.error is not None
                    else investigations.unwrap().total
                )
                tile.set_value(str(value), "Stored cases")
            else:
                tile.set_value(str(counts.get(key, 0)), "Stored records")
