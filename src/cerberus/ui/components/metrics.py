"""Dashboard metric tiles."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..theme.tokens import SPACING

UNAVAILABLE = "\u2014"


class MetricTile(QFrame):
    """A headline metric whose value is real or explicitly unavailable.

    Phase 1 has no data sources, so values default to an em dash. A tile must never
    display an invented count.
    """

    def __init__(
        self,
        label: str,
        value: str = UNAVAILABLE,
        hint: str = "",
        *,
        icon: QIcon | None = None,
        accent: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("MetricTile")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        if accent:
            self.setProperty("accent", accent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(SPACING["xs"])

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel(label.upper())
        self.label.setObjectName("MetricLabel")
        self.icon_label = QLabel()
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        if icon is not None:
            self.icon_label.setPixmap(icon.pixmap(15, 15))
        top.addWidget(self.label, 1)
        top.addWidget(self.icon_label)

        self.value = QLabel(value)
        self.value.setObjectName("MetricValue")
        if accent:
            self.value.setProperty("accent", accent)
        self.hint = QLabel(hint)
        self.hint.setObjectName("MetricHint")
        self.hint.setWordWrap(True)
        self.hint.setVisible(bool(hint))

        layout.addLayout(top)
        layout.addWidget(self.value)
        layout.addWidget(self.hint)
        self.setAccessibleName(f"{label}: {value}")

    def set_value(self, value: str, hint: str | None = None) -> None:
        self.value.setText(value)
        if hint is not None:
            self.set_hint(hint)
        self.setAccessibleName(f"{self.label.text().title()}: {value}")

    def set_hint(self, hint: str) -> None:
        self.hint.setText(hint)
        self.hint.setVisible(bool(hint))
