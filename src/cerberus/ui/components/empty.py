"""Reusable empty-state block for cards and inspectors."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ..theme.icons import make_icon
from ..theme.tokens import SPACING


class EmptyState(QWidget):
    """Centered icon, title, message, and an optional action.

    The block is intentionally plain: it names the missing capability and the phase that
    provides it. It never substitutes sample records.
    """

    def __init__(
        self,
        title: str,
        message: str,
        *,
        icon: QIcon | None = None,
        icon_name: str = "database",
        action: QPushButton | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 22, 18, 22)
        layout.setSpacing(SPACING["xs"])
        layout.addStretch(1)

        self.icon_label = QLabel()
        self.icon_label.setObjectName("EmptyStateIcon")
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setPixmap((icon or make_icon(icon_name, "#63748d", 30)).pixmap(30, 30))
        self.title_label = QLabel(title)
        self.title_label.setObjectName("EmptyStateTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setWordWrap(True)
        self.message_label = QLabel(message)
        self.message_label.setObjectName("EmptyStateMessage")
        self.message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message_label.setWordWrap(True)
        self.message_label.setMaximumWidth(520)

        layout.addWidget(self.icon_label)
        layout.addWidget(self.title_label)
        layout.addWidget(
            self.message_label, 0, Qt.AlignmentFlag.AlignHCenter
        )
        if action is not None:
            layout.addSpacing(SPACING["sm"])
            layout.addWidget(action, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)

    def set_message(self, title: str, message: str) -> None:
        self.title_label.setText(title)
        self.message_label.setText(message)
