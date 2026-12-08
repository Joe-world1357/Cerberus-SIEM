"""Dashboard page (FR-P1-002, FR-P2-007).

Counts and lists come from the local SQLite database through ``CerberusService``.
Capabilities that do not exist yet are still labelled as unavailable rather than
simulated.
"""

from __future__ import annotations

import platform
import sys
from datetime import datetime

from PySide6.QtCore import QLibraryInfo, Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ... import __version__
from ...application.container import ApplicationContext
from ...application.services import DashboardStats
from ...domain.enums import HealthStatus
from ..components.badges import StatusBadge
from ..components.buttons import ghost_button
from ..components.layout import Card, DetailField, Divider
from ..components.metrics import UNAVAILABLE, MetricTile
from ..components.states import PageState, StateView
from ..formatting import format_short_timestamp, severity_label
from ..theme.icons import make_icon
from ..theme.tokens import SPACING
from .base import BasePage


class DashboardPage(BasePage):
    page_key = "dashboard"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        context: ApplicationContext | None = None,
    ) -> None:
        super().__init__(
            "Dashboard",
            "Local security posture. Counts come from the local SQLite database.",
            parent,
            context=context,
        )
        self.header.set_meta(f"BUILD {__version__}")

        self.refresh_button = ghost_button(
            "Refresh view", tooltip="Re-read persisted records from the local database"
        )
        self.refresh_button.clicked.connect(self.refresh)
        self.header.add_action(self.refresh_button)

        self.last_checked = QLabel("Not loaded yet")
        self.last_checked.setObjectName("TopBarMeta")
        self.header.add_action(self.last_checked)

        self.banner = self.add_banner(
            "Local SQLite storage is active. Event collection, scanning, detection, "
            "and response are not implemented in this build; tiles show only records "
            "already persisted.",
            "info",
        )

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["lg"])

        layout.addWidget(self._build_metrics())
        layout.addLayout(self._build_primary_row())
        layout.addLayout(self._build_secondary_row())
        layout.addLayout(self._build_tertiary_row())

        self.state_view = StateView(content)
        self.state_view.set_state(PageState.SUCCESS)
        self.body.addWidget(self.state_view, 1)

    # -------------------------------------------------------------------- sections

    def _build_metrics(self) -> QWidget:
        row = QWidget()
        grid = QGridLayout(row)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(SPACING["md"])

        self.alert_metric = MetricTile(
            "Active alerts",
            UNAVAILABLE,
            "No records loaded",
            icon=make_icon("alerts", "#607594", 15),
            accent="danger",
        )
        self.scan_metric = MetricTile(
            "Scans recorded",
            UNAVAILABLE,
            "No records loaded",
            icon=make_icon("scanner", "#607594", 15),
        )
        self.event_metric = MetricTile(
            "Events stored",
            UNAVAILABLE,
            "No records loaded",
            icon=make_icon("activity", "#607594", 15),
        )
        self.quarantine_metric = MetricTile(
            "Quarantined files",
            UNAVAILABLE,
            "No records loaded",
            icon=make_icon("quarantine", "#607594", 15),
        )
        for column, tile in enumerate(
            (
                self.alert_metric,
                self.scan_metric,
                self.event_metric,
                self.quarantine_metric,
            )
        ):
            grid.addWidget(tile, 0, column)
            grid.setColumnStretch(column, 1)
        return row

    def _build_primary_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(SPACING["lg"])
        row.addWidget(self._build_monitoring_card(), 1)
        row.addWidget(self._build_findings_card(), 1)
        return row

    def _build_secondary_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(SPACING["lg"])
        row.addWidget(self._build_scans_card(), 1)
        row.addWidget(self._build_activity_card(), 1)
        return row

    def _build_tertiary_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(SPACING["lg"])
        row.addWidget(self._build_health_card(), 3)
        row.addWidget(self._build_system_card(), 2)
        return row

    def _build_monitoring_card(self) -> Card:
        card = Card("Storage status", "Local SQLite database")
        line = QHBoxLayout()
        line.setSpacing(SPACING["sm"])
        self.database_badge = StatusBadge(HealthStatus.UNKNOWN, "Checking")
        line.addWidget(self.database_badge)
        self.database_status = QLabel("Reading the local database\u2026")
        self.database_status.setObjectName("CardBody")
        self.database_status.setWordWrap(True)
        line.addWidget(self.database_status, 1)
        card.add_layout(line)

        card.add_widget(Divider())
        fields = QGridLayout()
        fields.setHorizontalSpacing(SPACING["lg"])
        fields.setVerticalSpacing(SPACING["sm"])
        self.schema_field = DetailField("Schema version", UNAVAILABLE, mono=True)
        self.rules_field = DetailField("Detection rules", UNAVAILABLE)
        self.quarantine_count_field = DetailField("Quarantine records", UNAVAILABLE)
        fields.addWidget(self.schema_field, 0, 0)
        fields.addWidget(self.rules_field, 0, 1)
        fields.addWidget(self.quarantine_count_field, 1, 0)
        card.add_layout(fields)

        detail = QLabel(
            "Event collection arrives in Phase 4, detection in Phase 5, and response "
            "in Phase 7. This page never infers monitoring from missing data."
        )
        detail.setObjectName("CardBodyDim")
        detail.setWordWrap(True)
        card.add_widget(detail)
        return card

    def _build_findings_card(self) -> Card:
        card = Card("Recent findings", "Most recent persisted alerts")
        self.findings_body = QLabel("No alerts are stored.")
        self.findings_body.setObjectName("CardBody")
        self.findings_body.setWordWrap(True)
        self.findings_body.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        card.add_widget(self.findings_body)
        card.add_widget(Divider())
        row = QHBoxLayout()
        self.findings_badge = StatusBadge(HealthStatus.UNAVAILABLE, "No alerts")
        row.addWidget(self.findings_badge)
        note = QLabel("Detection findings are produced in Phase 5")
        note.setObjectName("CardBodyDim")
        note.setWordWrap(True)
        row.addWidget(note, 1)
        card.add_layout(row)
        return card

    def _build_scans_card(self) -> Card:
        card = Card("Recent scans", "Persisted manual scan summaries")
        self.scans_body = QLabel("No scans are recorded.")
        self.scans_body.setObjectName("CardBody")
        self.scans_body.setWordWrap(True)
        self.scans_body.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        card.add_widget(self.scans_body)
        return card

    def _build_activity_card(self) -> Card:
        card = Card("Recent activity", "Most recent persisted events")
        self.activity_body = QLabel("No events are stored.")
        self.activity_body.setObjectName("CardBody")
        self.activity_body.setWordWrap(True)
        self.activity_body.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        card.add_widget(self.activity_body)
        return card

    def _build_health_card(self) -> Card:
        card = Card("Component health", "Status reported by each service")
        components = (
            ("Database", "Available now"),
            ("File scanner", "Scanning arrives in Phase 3"),
            ("Event collector", "Collection arrives in Phase 4"),
            ("Detection engine", "Rules arrive in Phase 5"),
            ("Response", "Quarantine arrives in Phase 7"),
        )
        self.health_labels: dict[str, StatusBadge] = {}
        for index, (name, detail) in enumerate(components):
            if index:
                card.add_widget(Divider())
            row = QHBoxLayout()
            row.setSpacing(SPACING["sm"])
            label = QLabel(name)
            label.setObjectName("SettingsTitle")
            hint = QLabel(detail)
            hint.setObjectName("SettingsDescription")
            hint.setWordWrap(True)
            badge = StatusBadge(
                HealthStatus.HEALTHY if name == "Database" else HealthStatus.UNAVAILABLE
            )
            self.health_labels[name] = badge
            row.addWidget(label)
            row.addStretch(1)
            row.addWidget(hint)
            row.addWidget(badge)
            card.add_layout(row)
        return card

    def _build_system_card(self) -> Card:
        card = Card("System information", "Read from the running application")
        rows = (
            ("Application", f"Cerberus {__version__}"),
            ("Platform", platform.platform()),
            ("Python", sys.version.split()[0]),
            ("Qt", QLibraryInfo.version().toString()),
            ("Architecture", platform.machine()),
        )
        for index, (name, value) in enumerate(rows):
            if index:
                card.add_widget(Divider())
            field = DetailField(name, value, mono=True)
            field.value.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            card.add_widget(field)
        return card

    # --------------------------------------------------------------------- actions

    def refresh(self) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        services = self.services
        if services is None:
            self.last_checked.setText(f"Checked {timestamp} \u2014 database unavailable")
            self._render_unavailable()
            return

        result = services.dashboard()
        if result.error is not None:
            self.last_checked.setText(f"Checked {timestamp} \u2014 read failed")
            self.state_view.show_error(
                "Could not read the local database", result.error.message
            )
            return

        stats = result.unwrap()
        self.last_checked.setText(f"Checked {timestamp}")
        self._render_stats(stats)

    def _render_unavailable(self) -> None:
        message = self.context_error or "The local database is unavailable."
        self.state_view.show_error("Local database unavailable", message)

    def _render_stats(self, stats: DashboardStats) -> None:
        self.alert_metric.set_value(str(stats.alerts), "All persisted alerts")
        self.scan_metric.set_value(str(stats.scans), "All persisted scan summaries")
        self.event_metric.set_value(str(stats.events), "All persisted events")
        self.quarantine_metric.set_value(
            str(stats.quarantine), "All persisted quarantine records"
        )

        self.database_badge.set_status(HealthStatus.HEALTHY, "Ready")
        health = self.context.require_health() if self.context is not None else None
        schema = "\u2014" if health is None or not health.schema_version else health.schema_version
        self.schema_field.set_value(schema)
        self.rules_field.set_value(str(stats.rules))
        self.quarantine_count_field.set_value(str(stats.quarantine))
        self.database_status.setText(
            "Local SQLite database is open and migrated."
            if health is None
            else f"Local SQLite database at {health.db_path}"
        )

        if stats.recent_alerts:
            lines = [
                f"\u2022 [{severity_label(alert.severity)}] {alert.title} "
                f"\u2014 {format_short_timestamp(alert.created_at)}"
                for alert in stats.recent_alerts
            ]
            self.findings_body.setText("\n".join(lines))
            self.findings_badge.set_status(HealthStatus.HEALTHY, "Stored")
        else:
            self.findings_body.setText("No alerts are stored.")
            self.findings_badge.set_status(HealthStatus.UNAVAILABLE, "No alerts")

        if stats.recent_scans:
            self.scans_body.setText(
                "\n".join(
                    f"\u2022 {scan.target_path} \u2014 {scan.status.value} "
                    f"({scan.files_scanned} files, {scan.threats_detected} threats)"
                    for scan in stats.recent_scans
                )
            )
        else:
            self.scans_body.setText("No scans are recorded.")

        if stats.recent_events:
            self.activity_body.setText(
                "\n".join(
                    f"\u2022 {format_short_timestamp(event.timestamp)} "
                    f"[{event.severity.value}] {event.message}"
                    for event in stats.recent_events
                )
            )
        else:
            self.activity_body.setText("No events are stored.")

        self.state_view.set_state(PageState.SUCCESS)

    def system_rows(self) -> tuple[tuple[str, str], ...]:
        """Expose the real system values for tests and diagnostics."""
        return (
            ("Application", f"Cerberus {__version__}"),
            ("Platform", platform.platform()),
            ("Python", sys.version.split()[0]),
            ("Qt", QLibraryInfo.version().toString()),
        )
