"""Confirmation and message dialogs (FR-P1-004)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..theme.tokens import SPACING
from .buttons import danger_button, primary_button, secondary_button


class ConfirmDialog(QDialog):
    """Explicit confirmation for a destructive or sensitive action.

    Confirmation is a hard requirement for quarantine and restore operations
    (FR-P7-002/FR-P7-006). This dialog only collects the answer; the caller performs
    the action and must treat a missing confirmation as ``not_confirmed``.
    """

    def __init__(
        self,
        title: str,
        message: str,
        *,
        confirm_text: str = "Confirm",
        destructive: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("AppDialog")
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(SPACING["md"])

        title_label = QLabel(title)
        title_label.setObjectName("DialogTitle")
        title_label.setWordWrap(True)
        message_label = QLabel(message)
        message_label.setObjectName("DialogMessage")
        message_label.setWordWrap(True)

        layout.addWidget(title_label)
        layout.addWidget(message_label)
        layout.addSpacing(SPACING["xs"])

        buttons = QHBoxLayout()
        buttons.setSpacing(SPACING["sm"])
        buttons.addStretch(1)
        self.cancel_button = secondary_button("Cancel")
        self.cancel_button.setObjectName("SecondaryButton")
        self.cancel_button.clicked.connect(self.reject)
        self.confirm_button = (
            danger_button(confirm_text) if destructive else primary_button(confirm_text)
        )
        self.confirm_button.clicked.connect(self.accept)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.confirm_button)
        layout.addLayout(buttons)

        self.cancel_button.setDefault(False)
        self.confirm_button.setDefault(not destructive)
        self.cancel_button.setFocus()

    @classmethod
    def ask(
        cls,
        parent: QWidget | None,
        title: str,
        message: str,
        *,
        confirm_text: str = "Confirm",
        destructive: bool = False,
    ) -> bool:
        dialog = cls(
            title,
            message,
            confirm_text=confirm_text,
            destructive=destructive,
            parent=parent,
        )
        return dialog.exec() == QDialog.DialogCode.Accepted


class MessageDialog(QDialog):
    """Informational dialog with a single acknowledgement button."""

    def __init__(
        self,
        title: str,
        message: str,
        *,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("AppDialog")
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(SPACING["md"])

        title_label = QLabel(title)
        title_label.setObjectName("DialogTitle")
        title_label.setWordWrap(True)
        message_label = QLabel(message)
        message_label.setObjectName("DialogMessage")
        message_label.setWordWrap(True)
        layout.addWidget(title_label)
        layout.addWidget(message_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.ok_button = QPushButton("Close")
        self.ok_button.setObjectName("PrimaryButton")
        self.ok_button.clicked.connect(self.accept)
        buttons.addWidget(self.ok_button)
        layout.addLayout(buttons)
        self.ok_button.setDefault(True)
