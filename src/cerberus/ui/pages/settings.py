"""Settings page (FR-P1-002, FR-P1-007).

Appearance is the only fully implemented setting in Phase 1. Every other control is
disabled with the owning phase named, so the page never claims a capability that does
not exist.
"""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ... import __version__
from ...application.config import (
    LOG_LEVELS,
    RETENTION_ENABLED_KEY,
    RETENTION_EVENTS_DAYS_KEY,
)
from ...application.container import ApplicationContext
from ...logging_setup import set_log_level
from ..components.layout import Card, DetailField, Divider
from ..persistence import save_theme_name
from ..theme.manager import ThemeManager
from ..theme.tokens import SPACING
from .base import BasePage


class SettingsPage(BasePage):
    page_key = "settings"

    def __init__(
        self,
        theme_manager: ThemeManager,
        settings: QSettings,
        parent: QWidget | None = None,
        *,
        context: ApplicationContext | None = None,
    ) -> None:
        super().__init__(
            "Settings",
            "Application behavior, privacy, and maintenance.",
            parent,
            context=context,
        )
        self._themes = theme_manager
        self._settings = settings

        self.add_widget(self._build_appearance_card())
        self.add_widget(self._build_logging_card())
        self.add_widget(self._build_storage_card())
        self.add_widget(self._build_monitoring_card())
        self.add_widget(self._build_detection_card())
        self.add_widget(self._build_retention_card())
        self.add_widget(self._build_privacy_card())
        self.add_widget(self._build_about_card())

        theme_manager.themeChanged.connect(self._sync_theme_combo)

    # ------------------------------------------------------------------ appearance

    def _build_appearance_card(self) -> Card:
        card = Card("Appearance", "Applied immediately and remembered on this machine")

        row = QHBoxLayout()
        row.setSpacing(SPACING["md"])
        text = QVBoxLayout()
        text.setSpacing(1)
        title = QLabel("Theme")
        title.setObjectName("SettingsTitle")
        description = QLabel("Switch between the dark and light design tokens.")
        description.setObjectName("SettingsDescription")
        text.addWidget(title)
        text.addWidget(description)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Dark", "dark")
        self.theme_combo.addItem("Light", "light")
        index = self.theme_combo.findData(self._themes.current.name)
        self.theme_combo.setCurrentIndex(max(index, 0))
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)

        row.addLayout(text, 1)
        row.addWidget(self.theme_combo)
        card.add_layout(row)
        return card

    def _on_theme_changed(self, _index: int) -> None:
        name = self.theme_combo.currentData()
        if not isinstance(name, str):
            return
        self._themes.set_theme(name)
        save_theme_name(self._settings, name)

    def _sync_theme_combo(self, theme: object) -> None:
        name = getattr(theme, "name", None)
        if not isinstance(name, str):
            return
        self.theme_combo.blockSignals(True)
        index = self.theme_combo.findData(name)
        if index >= 0:
            self.theme_combo.setCurrentIndex(index)
        self.theme_combo.blockSignals(False)

    # --------------------------------------------------------------------- logging

    def _build_logging_card(self) -> Card:
        card = Card("Logging", "Level is stored in the local configuration table")
        row = QHBoxLayout()
        row.setSpacing(SPACING["md"])
        text = QVBoxLayout()
        text.setSpacing(1)
        title = QLabel("Application log level")
        title.setObjectName("SettingsTitle")
        description = QLabel(
            "Structured JSON logs are written to the state directory with redaction."
        )
        description.setObjectName("SettingsDescription")
        description.setWordWrap(True)
        text.addWidget(title)
        text.addWidget(description)

        self.log_level_combo = QComboBox()
        self.log_level_combo.addItems(list(LOG_LEVELS))
        config = None if self.context is None else self.context.config
        if config is None:
            self.log_level_combo.setEnabled(False)
            self.log_level_combo.setToolTip("The local configuration is unavailable")
        else:
            index = self.log_level_combo.findText(config.log_level())
            self.log_level_combo.setCurrentIndex(max(index, 0))
            self.log_level_combo.currentTextChanged.connect(self._on_log_level_changed)

        row.addLayout(text, 1)
        row.addWidget(self.log_level_combo)
        card.add_layout(row)
        return card

    def _on_log_level_changed(self, level: str) -> None:
        config = None if self.context is None else self.context.config
        if config is None:
            return
        result = config.set_log_level(level)
        if result.error is not None:
            return
        try:
            set_log_level(level)
        except ValueError:
            return

    # --------------------------------------------------------------------- storage

    def _build_storage_card(self) -> Card:
        card = Card("Storage", "Local SQLite database and schema")
        health = None if self.context is None else self.context.require_health()
        rows = (
            ("Database", "\u2014" if health is None else health.db_path),
            (
                "Schema version",
                "\u2014"
                if health is None or not health.schema_version
                else health.schema_version,
            ),
            (
                "Tables",
                "\u2014"
                if health is None or not health.table_counts
                else ", ".join(
                    f"{name}={count}" for name, count in sorted(health.table_counts.items())
                ),
            ),
        )
        for index, (name, value) in enumerate(rows):
            if index:
                card.add_widget(Divider())
            field = DetailField(name, value, mono=True)
            card.add_widget(field)
        return card

    # ------------------------------------------------------------------- monitoring

    def _build_monitoring_card(self) -> Card:
        card = Card("Monitoring", "Host event collection and scan defaults")

        self.monitoring_toggle = self._toggle_row(
            card,
            "Start monitoring at launch",
            "Event sources and required permissions are approved in Phase 4.",
        )
        self.scan_toggle = self._toggle_row(
            card,
            "Scan downloaded files automatically",
            "Automatic scanning is not part of the Phase 3 scope.",
        )
        self.exclusions_button = self._action_row(
            card,
            "Scan exclusions",
            "Exclusion patterns are validated by the Phase 3 scanner.",
            "Edit exclusions\u2026",
        )
        return card

    # -------------------------------------------------------------------- detection

    def _build_detection_card(self) -> Card:
        card = Card("Detection", "Rules, versions, and testing")

        self.rules_button = self._action_row(
            card,
            "Detection rules",
            "Rule format, validation, and versioning are approved in Phase 5.",
            "Manage rules\u2026",
        )
        return card

    # ------------------------------------------------------------------- retention

    def _build_retention_card(self) -> Card:
        card = Card("Data retention", "Opt-in only; nothing is deleted automatically")
        config = None if self.context is None else self.context.config

        self.retention_toggle = QCheckBox(
            "Allow deletion of events older than the retention window"
        )
        self.retention_days = QSpinBox()
        self.retention_days.setRange(1, 3650)
        self.retention_days.setSuffix(" days")
        self.retention_status = QLabel("Retention is disabled.")
        self.retention_status.setObjectName("SettingsDescription")
        self.retention_status.setWordWrap(True)
        self.retention_preview_button = QPushButton("Preview")
        self.retention_preview_button.setObjectName("SecondaryButton")
        self.retention_purge_button = QPushButton("Purge now\u2026")
        self.retention_purge_button.setObjectName("SecondaryButton")

        if config is None:
            for control in (
                self.retention_toggle,
                self.retention_days,
                self.retention_preview_button,
                self.retention_purge_button,
            ):
                control.setEnabled(False)
                control.setToolTip("The local configuration is unavailable")
        else:
            self.retention_toggle.setChecked(config.retention_enabled())
            self.retention_days.setValue(config.retention_days())
            self.retention_toggle.toggled.connect(self._on_retention_toggled)
            self.retention_days.valueChanged.connect(self._on_retention_days_changed)
            self.retention_preview_button.clicked.connect(self._preview_retention)
            self.retention_purge_button.clicked.connect(self._purge_retention)
            self._sync_retention_state()

        row = QHBoxLayout()
        row.setSpacing(SPACING["sm"])
        row.addWidget(self.retention_toggle, 1)
        row.addWidget(self.retention_days)
        card.add_layout(row)

        actions = QHBoxLayout()
        actions.setSpacing(SPACING["sm"])
        actions.addWidget(self.retention_status, 1)
        actions.addWidget(self.retention_preview_button)
        actions.addWidget(self.retention_purge_button)
        card.add_layout(actions)

        note = QLabel(
            "Retention policy remains an open decision (ADR-013). Even when enabled, a "
            "purge only runs after explicit confirmation and never on a schedule."
        )
        note.setObjectName("CardBodyDim")
        note.setWordWrap(True)
        card.add_widget(note)
        return card

    def _sync_retention_state(self) -> None:
        enabled = self.retention_toggle.isChecked()
        self.retention_purge_button.setEnabled(enabled)
        self.retention_status.setText(
            "Retention is enabled for events; no automatic deletion runs."
            if enabled
            else "Retention is disabled; nothing will be deleted."
        )

    def _on_retention_toggled(self, enabled: bool) -> None:
        config = None if self.context is None else self.context.config
        if config is not None:
            config.set_bool(RETENTION_ENABLED_KEY, enabled)
        self._sync_retention_state()

    def _on_retention_days_changed(self, value: int) -> None:
        config = None if self.context is None else self.context.config
        if config is not None:
            config.set_int(RETENTION_EVENTS_DAYS_KEY, value)

    def _preview_retention(self) -> None:
        retention = None if self.context is None else self.context.retention
        if retention is None:
            self.retention_status.setText("Retention is unavailable.")
            return
        result = retention.preview()
        if result.error is not None:
            self.retention_status.setText(f"Preview failed: {result.error.message}")
            return
        preview = result.unwrap()
        self.retention_status.setText(
            f"{preview.events_older_than_cutoff} event(s) are older than "
            f"{preview.days} day(s)."
        )

    def _purge_retention(self) -> None:
        retention = None if self.context is None else self.context.retention
        if retention is None:
            return
        answer = QMessageBox.question(
            self,
            "Purge old events?",
            "This permanently deletes events older than the configured window. "
            "Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        result = retention.purge(confirm=True)
        if result.error is not None:
            self.retention_status.setText(f"Purge refused: {result.error.message}")
        else:
            self.retention_status.setText(f"Deleted {result.unwrap()} event(s).")

    # ---------------------------------------------------------------------- privacy

    def _build_privacy_card(self) -> Card:
        card = Card("Privacy", "Network and data handling")

        self.online_toggle = self._toggle_row(
            card,
            "Online file reputation lookups",
            "Disabled by default. If enabled later, only a SHA-256 hash is sent.",
        )
        self.online_toggle.setChecked(False)

        self.telemetry_toggle = self._toggle_row(
            card,
            "Send diagnostics",
            "No telemetry exists. Nothing is uploaded in this build.",
        )
        self.telemetry_toggle.setChecked(False)

        updates = QHBoxLayout()
        text = QVBoxLayout()
        text.setSpacing(1)
        title = QLabel("Updates")
        title.setObjectName("SettingsTitle")
        description = QLabel(
            "Update provider and signature verification are approved in Phase 8."
        )
        description.setObjectName("SettingsDescription")
        description.setWordWrap(True)
        text.addWidget(title)
        text.addWidget(description)
        self.update_button = QPushButton("Check for updates")
        self.update_button.setObjectName("SecondaryButton")
        self.update_button.setEnabled(False)
        self.update_button.setToolTip("Updates arrive in Phase 8")
        updates.addLayout(text, 1)
        updates.addWidget(self.update_button)
        card.add_layout(updates)
        return card

    # ------------------------------------------------------------------------ about

    def _build_about_card(self) -> Card:
        card = Card("About", "Runtime and storage locations")

        data_home = os.environ.get("XDG_DATA_HOME")
        data_dir = (
            Path(data_home) / "cerberus"
            if data_home
            else Path.home() / ".local" / "share" / "cerberus"
        )
        health = None if self.context is None else self.context.require_health()
        if health is not None and health.db_path not in ("unavailable", ""):
            data_dir = Path(health.db_path).parent
        rows = (
            ("Version", f"Cerberus {__version__}"),
            ("Platform", platform.platform()),
            ("Python", sys.version.split()[0]),
            ("Data directory", str(data_dir)),
        )
        for index, (name, value) in enumerate(rows):
            if index:
                card.add_widget(Divider())
            row = QHBoxLayout()
            label = QLabel(name)
            label.setObjectName("SettingsTitle")
            value_label = QLabel(value)
            value_label.setObjectName("SettingsValue")
            value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            row.addWidget(label)
            row.addStretch(1)
            row.addWidget(value_label, 1)
            card.add_layout(row)
        return card

    # ---------------------------------------------------------------------- helpers

    def _toggle_row(self, card: Card, title_text: str, description: str) -> QCheckBox:
        row = QHBoxLayout()
        row.setSpacing(SPACING["md"])
        text = QVBoxLayout()
        text.setSpacing(1)
        title = QLabel(title_text)
        title.setObjectName("SettingsTitle")
        description_label = QLabel(description)
        description_label.setObjectName("SettingsDescription")
        description_label.setWordWrap(True)
        text.addWidget(title)
        text.addWidget(description_label)

        toggle = QCheckBox()
        toggle.setEnabled(False)
        toggle.setToolTip("Not available in this build")

        row.addLayout(text, 1)
        row.addWidget(toggle, 0, Qt.AlignmentFlag.AlignVCenter)
        card.add_layout(row)
        return toggle

    def _action_row(
        self, card: Card, title_text: str, description: str, button_text: str
    ) -> QPushButton:
        row = QHBoxLayout()
        row.setSpacing(SPACING["md"])
        text = QVBoxLayout()
        text.setSpacing(1)
        title = QLabel(title_text)
        title.setObjectName("SettingsTitle")
        description_label = QLabel(description)
        description_label.setObjectName("SettingsDescription")
        description_label.setWordWrap(True)
        text.addWidget(title)
        text.addWidget(description_label)

        button = QPushButton(button_text)
        button.setObjectName("SecondaryButton")
        button.setEnabled(False)
        button.setToolTip("Not available in this build")

        row.addLayout(text, 1)
        row.addWidget(button)
        card.add_layout(row)
        return button
