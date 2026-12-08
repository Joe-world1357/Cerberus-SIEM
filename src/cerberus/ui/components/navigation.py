"""Sidebar navigation (FR-P1-001, FR-P1-002)."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ... import __version__
from ..theme.icons import make_nav_icon
from ..theme.tokens import DARK, SPACING, Theme


@dataclass(frozen=True, slots=True)
class NavSection:
    """A group of navigation destinations."""

    title: str
    items: tuple[tuple[str, str], ...]


NAV_SECTIONS: tuple[NavSection, ...] = (
    NavSection("OVERVIEW", (("dashboard", "Dashboard"),)),
    NavSection("PROTECTION", (("scanning", "File Scanning"),)),
    NavSection(
        "DETECTION",
        (
            ("alerts", "Alerts"),
            ("activity", "Activity"),
            ("log_analysis", "Log Analysis"),
        ),
    ),
    NavSection(
        "RESPONSE",
        (
            ("investigations", "Investigations"),
            ("quarantine", "Quarantine"),
        ),
    ),
    NavSection(
        "SYSTEM",
        (
            ("reports", "Reports"),
            ("settings", "Settings"),
        ),
    ),
)

_ICONS = {
    "dashboard": "dashboard",
    "scanning": "scanner",
    "alerts": "alerts",
    "activity": "activity",
    "log_analysis": "log",
    "investigations": "investigation",
    "quarantine": "quarantine",
    "reports": "reports",
    "settings": "settings",
}


class Sidebar(QFrame):
    """Fixed navigation rail with one exclusive button per page."""

    navigationRequested = Signal(str)

    def __init__(
        self, parent: QWidget | None = None, theme: Theme = DARK
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(226)
        self._theme = theme

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 16, 12, 12)
        layout.setSpacing(0)

        layout.addLayout(self._build_brand())
        layout.addSpacing(SPACING["sm"])

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}

        for section_index, section in enumerate(NAV_SECTIONS):
            if section_index:
                layout.addSpacing(10)
            for key, text in section.items:
                button = QPushButton(text)
                button.setObjectName("NavItem")
                button.setCheckable(True)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setAccessibleName(f"Open {text}")
                button.setToolTip(f"Open {text}")
                button.setIcon(make_nav_icon(_ICONS[key], theme))
                button.setIconSize(QSize(16, 16))
                button.clicked.connect(
                    lambda _checked=False, page_key=key: self.navigationRequested.emit(
                        page_key
                    )
                )
                self._group.addButton(button)
                self.buttons[key] = button
                layout.addWidget(button)

        layout.addStretch(1)
        layout.addWidget(self._build_footer())

    # --------------------------------------------------------------------- theme

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        for key, button in self.buttons.items():
            button.setIcon(make_nav_icon(_ICONS[key], theme))

    # ------------------------------------------------------------------- widgets

    def _build_brand(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(6, 0, 0, 0)
        row.setSpacing(SPACING["sm"])

        mark = QLabel("C")
        mark.setObjectName("BrandMark")
        mark.setFixedSize(32, 32)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)

        text = QVBoxLayout()
        text.setSpacing(0)
        title = QLabel("Cerberus")
        title.setObjectName("BrandTitle")
        subtitle = QLabel("SECURITY OPERATIONS")
        subtitle.setObjectName("BrandSubtitle")
        text.addWidget(title)
        text.addWidget(subtitle)

        row.addWidget(mark)
        row.addLayout(text, 1)
        return row

    def _build_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("SidebarFooterCard")
        layout = QVBoxLayout(footer)
        layout.setContentsMargins(10, 9, 10, 9)
        layout.setSpacing(3)

        version_label = QLabel("VERSION")
        version_label.setObjectName("FooterLabel")
        version = QLabel(__version__)
        version.setObjectName("FooterValue")

        note = QLabel("Local-only build \u2014 no security services connected")
        note.setObjectName("SidebarFooter")
        note.setWordWrap(True)

        layout.addWidget(version_label)
        layout.addWidget(version)
        layout.addWidget(note)
        return footer

    # ------------------------------------------------------------------ selection

    def set_active(self, key: str) -> None:
        button = self.buttons.get(key)
        if button is not None:
            button.setChecked(True)
