"""Activity page backed by persisted events (Phase 2 foundation, FR-P2-004)."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QWidget

from ...application.container import ApplicationContext
from ...application.services import CerberusService
from ...contracts.types import PageRequest
from ..components.filters import FilterBar
from ..components.metrics import UNAVAILABLE, MetricTile
from ..components.states import PageState
from ..components.tables import DataTable
from ..formatting import (
    SEVERITY_OPTIONS,
    format_timestamp,
    parse_severity,
    severity_label,
)
from ..theme.tokens import SPACING
from .base import BasePage


class ActivityPage(BasePage):
    page_key = "activity"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        context: ApplicationContext | None = None,
    ) -> None:
        super().__init__(
            "Activity",
            "Normalized security events from the host and imported logs.",
            parent,
            context=context,
        )
        self.banner = self.add_banner(
            "Events are read from the local database. Collection and log ingestion "
            "arrive in Phase 4; this page never fabricates activity.",
            "info",
        )

        metrics = QHBoxLayout()
        metrics.setSpacing(SPACING["md"])
        self.event_metric = MetricTile("Events today", UNAVAILABLE, "No records loaded")
        self.critical_metric = MetricTile(
            "Critical events", UNAVAILABLE, "No severity data", accent="danger"
        )
        self.source_metric = MetricTile(
            "Active sources", UNAVAILABLE, "No source is connected"
        )
        for tile in (self.event_metric, self.critical_metric, self.source_metric):
            metrics.addWidget(tile, 1)
        self.add_layout(metrics)

        self.filters = FilterBar()
        self.search = self.filters.add_search("Search activity")
        self.severity_filter = self.filters.add_filter("SEVERITY", SEVERITY_OPTIONS)
        self.source_filter = self.filters.add_filter("SOURCE", ["All"])
        self.search.textChanged.connect(lambda _text: self.refresh())
        self.severity_filter.currentIndexChanged.connect(lambda _i: self.refresh())
        self.source_filter.currentIndexChanged.connect(lambda _i: self.refresh())
        self.add_widget(self.filters)

        self.table = DataTable(
            ("Timestamp", "Source", "Category", "Severity", "Message"),
            empty_title="No activity",
            empty_message="No host events or imported-log records are stored.",
        )
        self.state_view = self.make_state(
            self.table,
            state=PageState.EMPTY,
            title="No activity",
            message="No host events or imported-log records are stored.",
        )
        self.body.setSpacing(SPACING["md"])

        self.refresh()

    def refresh(self) -> None:
        services = self.services
        if services is None:
            self.table.clear()
            self.state_view.show_error(
                "Local database unavailable",
                self.context_error or "The local database is not available.",
            )
            return

        self._load_sources(services)
        self._refresh_metrics(services)
        severity = parse_severity(self.severity_filter.currentText())
        source_text = self.source_filter.currentText().strip()
        result = services.events(
            text=self.search.text().strip() or None,
            severities=() if severity is None else (severity,),
            sources=() if source_text in ("", "All") else (source_text,),
            page=PageRequest(limit=500),
        )
        if result.error is not None:
            self.table.clear()
            self.state_view.show_error(
                "Could not read activity", result.error.message
            )
            return

        events = result.unwrap().items
        rows = [
            (
                format_timestamp(event.timestamp),
                event.source,
                event.category,
                severity_label(event.severity),
                event.message,
            )
            for event in events
        ]
        self.table.set_rows(rows)
        if rows:
            self.state_view.set_state(PageState.SUCCESS)
        else:
            self.state_view.show_empty(
                "No matching activity",
                "No events match the current filters.",
            )

    def _refresh_metrics(self, services: CerberusService) -> None:
        result = services.event_stats()
        if result.error is not None:
            return
        stats = result.unwrap()
        self.event_metric.set_value(str(stats.today), "Since local midnight")
        self.critical_metric.set_value(str(stats.critical), "All stored critical events")
        self.source_metric.set_value(str(len(stats.sources)), "Distinct event sources")

    def _load_sources(self, services: CerberusService) -> None:
        result = services.event_stats()
        if result.error is not None:
            return
        sources = result.unwrap().sources
        current = self.source_filter.currentText()
        try:
            self.source_filter.blockSignals(True)
            self.source_filter.clear()
            self.source_filter.addItem("All")
            self.source_filter.addItems(list(sources))
            index = self.source_filter.findText(current)
            self.source_filter.setCurrentIndex(max(index, 0))
        finally:
            self.source_filter.blockSignals(False)

