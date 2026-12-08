"""Investigations page backed by persisted cases (Phase 2 foundation)."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from ...application.container import ApplicationContext
from ...contracts.types import PageRequest
from ...domain.entities import Investigation
from ..components.buttons import primary_button
from ..components.layout import Card
from ..components.states import PageState
from ..components.tables import DataTable
from ..formatting import (
    format_timestamp,
    investigation_status_label,
    severity_label,
)
from ..theme.tokens import SPACING
from .base import BasePage


class InvestigationsPage(BasePage):
    page_key = "investigations"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        context: ApplicationContext | None = None,
    ) -> None:
        super().__init__(
            "Investigations",
            "Correlate persisted alerts and events into a documented case timeline.",
            parent,
            context=context,
        )
        self._cases: tuple[Investigation, ...] = ()

        self.banner = self.add_banner(
            "Case records and their evidence links are read from the local database. "
            "Creating and editing cases arrives with the Phase 6 workflow.",
            "info",
        )

        self.new_button = primary_button(
            "New investigation",
            enabled=False,
            tooltip="The investigation workflow arrives in Phase 6",
        )
        self.header.add_action(self.new_button)

        split = QHBoxLayout()
        split.setSpacing(SPACING["lg"])
        split.addWidget(self._build_case_list(), 3)
        split.addWidget(self._build_timeline(), 2)
        self.add_layout(split)
        self.body.setSpacing(SPACING["md"])

        self.refresh()

    def _build_case_list(self) -> Card:
        card = Card("Case files", "Every case references persisted alerts and events")
        self.table = DataTable(
            ("Title", "Status", "Alerts", "Events", "Created", "Updated"),
            empty_title="No investigations",
            empty_message="No investigation has been recorded in the local database.",
        )
        self.table.table.itemSelectionChanged.connect(self._on_selection)
        self.state_view = self.make_state(
            self.table,
            state=PageState.EMPTY,
            title="No investigations",
            message="No investigation has been recorded in the local database.",
        )
        card.add_widget(self.state_view, 1)
        return card

    def _build_timeline(self) -> Card:
        card = Card("Case timeline", "Chronological evidence for the selected case")
        self.timeline = QLabel("No case selected.")
        self.timeline.setObjectName("CardBodyDim")
        self.timeline.setWordWrap(True)
        card.add_widget(self.timeline, 1)
        return card

    # --------------------------------------------------------------------- actions

    def refresh(self) -> None:
        services = self.services
        if services is None:
            self._cases = ()
            self.table.clear()
            self.state_view.show_error(
                "Local database unavailable",
                self.context_error or "The local database is not available.",
            )
            return

        result = services.investigations(page=PageRequest(limit=200))
        if result.error is not None:
            self._cases = ()
            self.table.clear()
            self.state_view.show_error(
                "Could not read investigations", result.error.message
            )
            return

        self._cases = result.unwrap().items
        rows = []
        for case in self._cases:
            alerts = services.investigation_alerts(case.id)
            events = services.investigation_events(case.id)
            alert_count = 0 if alerts.error is not None else len(alerts.unwrap())
            event_count = 0 if events.error is not None else len(events.unwrap())
            rows.append(
                (
                    case.title,
                    investigation_status_label(case.status),
                    str(alert_count),
                    str(event_count),
                    format_timestamp(case.created_at),
                    format_timestamp(case.updated_at),
                )
            )
        self.table.set_rows(rows)
        if rows:
            self.state_view.set_state(PageState.SUCCESS)
            self.table.table.selectRow(0)
        else:
            self.state_view.show_empty(
                "No investigations",
                "No investigation has been recorded in the local database.",
            )
            self._clear_timeline()

    def _on_selection(self) -> None:
        row = self.table.table.currentRow()
        if row < 0 or row >= len(self._cases):
            self._clear_timeline()
            return
        services = self.services
        if services is None:
            return
        case = self._cases[row]
        alerts = services.investigation_alerts(case.id)
        events = services.investigation_events(case.id)
        lines = [f"{case.title} \u2014 {investigation_status_label(case.status)}", ""]
        if alerts.error is None:
            for alert in alerts.unwrap():
                lines.append(
                    f"[{severity_label(alert.severity)}] {alert.title} "
                    f"\u2014 {format_timestamp(alert.created_at)}"
                )
        if events.error is None:
            for event in events.unwrap():
                lines.append(
                    f"{format_timestamp(event.timestamp)} "
                    f"[{event.severity.value}] {event.message}"
                )
        if len(lines) == 2:
            lines.append("No linked evidence is recorded for this case.")
        self.timeline.setText("\n".join(lines))

    def _clear_timeline(self) -> None:
        self.timeline.setText("No case selected.")
