"""Quarantine page backed by persisted records (Phase 2 foundation; FR-P2-004)."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...application.container import ApplicationContext
from ...contracts.types import PageRequest
from ..components.buttons import secondary_button
from ..components.layout import Card, Divider
from ..components.states import PageState
from ..components.tables import DataTable
from ..formatting import format_timestamp, quarantine_status_label
from ..theme.tokens import SPACING
from .base import BasePage


class QuarantinePage(BasePage):
    page_key = "quarantine"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        context: ApplicationContext | None = None,
    ) -> None:
        super().__init__(
            "Quarantine",
            "Review persisted isolation records and their integrity hashes.",
            parent,
            context=context,
        )
        self.banner = self.add_banner(
            "Quarantine records are read from the local database. Isolation and restore "
            "actions remain disabled until the Phase 7 privilege model exists.",
            "info",
        )

        self.verify_button = secondary_button(
            "Verify integrity",
            enabled=False,
            tooltip="Quarantine actions arrive in Phase 7",
        )
        self.restore_button = secondary_button(
            "Restore\u2026",
            enabled=False,
            tooltip="Restore arrives in Phase 7",
        )
        self.header.add_action(self.verify_button)
        self.header.add_action(self.restore_button)

        split = QHBoxLayout()
        split.setSpacing(SPACING["lg"])
        split.addWidget(self._build_store(), 3)
        split.addWidget(self._build_policy(), 2)
        self.add_layout(split)
        self.body.setSpacing(SPACING["md"])

        self.refresh()

    def _build_store(self) -> Card:
        card = Card("Quarantine store", "Isolated files with recorded SHA-256 hashes")
        self.table = DataTable(
            ("File", "Original path", "SHA-256", "Status", "Quarantined"),
            empty_title="No quarantined files",
            empty_message="No quarantine record is stored in the local database.",
        )
        self.state_view = self.make_state(
            self.table,
            state=PageState.EMPTY,
            title="No quarantined files",
            message="No quarantine record is stored in the local database.",
        )
        card.add_widget(self.state_view, 1)
        return card

    def _build_policy(self) -> Card:
        card = Card("Response policy", "Fixed safety rules for isolation and restore")
        rules = (
            ("Explicit confirmation", "Required before any file is moved."),
            ("Hash verification", "Checked before isolation and before restore."),
            ("Privilege boundary", "Handled by a separate helper, never by the UI."),
            ("Audit record", "Every action is written to the local audit log."),
        )
        for index, (title, detail) in enumerate(rules):
            if index:
                card.add_widget(Divider())
            row = QVBoxLayout()
            row.setSpacing(1)
            label = QLabel(title)
            label.setObjectName("SettingsTitle")
            description = QLabel(detail)
            description.setObjectName("SettingsDescription")
            description.setWordWrap(True)
            row.addWidget(label)
            row.addWidget(description)
            card.add_layout(row)
        return card

    def refresh(self) -> None:
        services = self.services
        if services is None:
            self.table.clear()
            self.state_view.show_error(
                "Local database unavailable",
                self.context_error or "The local database is not available.",
            )
            return

        result = services.quarantine(page=PageRequest(limit=200))
        if result.error is not None:
            self.table.clear()
            self.state_view.show_error(
                "Could not read quarantine records", result.error.message
            )
            return

        rows = [
            (
                record.original_path.rsplit("/", 1)[-1],
                record.original_path,
                record.sha256,
                quarantine_status_label(record.status),
                format_timestamp(record.quarantine_time),
            )
            for record in result.unwrap().items
        ]
        self.table.set_rows(rows)
        if rows:
            self.state_view.set_state(PageState.SUCCESS)
        else:
            self.state_view.show_empty(
                "No quarantined files",
                "No quarantine record is stored in the local database.",
            )
