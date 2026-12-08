"""Transient notifications (FR-P1-004)."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..theme.tokens import SPACING


class Toast(QFrame):
    """A single notification with an optional auto-dismiss timer."""

    def __init__(
        self,
        message: str,
        kind: str = "info",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setProperty("kind", kind)
        self.setMaximumWidth(420)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 9, 8, 9)
        layout.setSpacing(SPACING["sm"])

        self.label = QLabel(message)
        self.label.setObjectName("ToastText")
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.close_button = QPushButton("\u00d7")
        self.close_button.setObjectName("ToastClose")
        self.close_button.setFixedSize(22, 22)
        self.close_button.setAccessibleName("Dismiss notification")
        self.close_button.clicked.connect(self.dismiss)

        layout.addWidget(self.label, 1)
        layout.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)

    def dismiss(self) -> None:
        self.setVisible(False)
        self.deleteLater()


class ToastHost(QWidget):
    """Bottom-right stack of notifications layered over the main content."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ToastHost")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 18, 18)
        layout.setSpacing(SPACING["sm"])
        layout.addStretch(1)
        self._stack = QVBoxLayout()
        self._stack.setSpacing(SPACING["sm"])
        layout.addLayout(self._stack)
        self._toasts: list[Toast] = []
        self._timers: list[QTimer] = []

    @property
    def active_toasts(self) -> tuple[Toast, ...]:
        self._prune()
        return tuple(toast for toast in self._toasts if toast.isVisible())

    def _prune(self) -> None:
        """Drop references to toasts whose Qt object has already been deleted."""
        alive: list[Toast] = []
        for toast in self._toasts:
            try:
                toast.isVisible()
            except RuntimeError:
                continue
            alive.append(toast)
        self._toasts = alive

    def show_toast(self, message: str, kind: str = "info", timeout_ms: int = 6000) -> Toast:
        self._prune()
        toast = Toast(message, kind, self)
        self._stack.addWidget(toast, 0, Qt.AlignmentFlag.AlignRight)
        self._toasts.append(toast)
        if timeout_ms > 0:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(toast.dismiss)
            timer.start(timeout_ms)
            self._timers.append(timer)
        toast.show()
        return toast
