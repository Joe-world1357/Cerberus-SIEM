"""Small button factories with a consistent design-system role."""

from __future__ import annotations

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QPushButton, QWidget


def _make(
    text: str,
    object_name: str,
    *,
    enabled: bool = True,
    tooltip: str | None = None,
    icon: QIcon | None = None,
    parent: QWidget | None = None,
) -> QPushButton:
    button = QPushButton(text, parent)
    button.setObjectName(object_name)
    button.setEnabled(enabled)
    if icon is not None:
        button.setIcon(icon)
    if tooltip:
        button.setToolTip(tooltip)
    button.setAccessibleName(text)
    return button


def primary_button(
    text: str,
    *,
    enabled: bool = True,
    tooltip: str | None = None,
    icon: QIcon | None = None,
    parent: QWidget | None = None,
) -> QPushButton:
    return _make(
        text, "PrimaryButton", enabled=enabled, tooltip=tooltip, icon=icon, parent=parent
    )


def secondary_button(
    text: str,
    *,
    enabled: bool = True,
    tooltip: str | None = None,
    icon: QIcon | None = None,
    parent: QWidget | None = None,
) -> QPushButton:
    return _make(
        text, "SecondaryButton", enabled=enabled, tooltip=tooltip, icon=icon, parent=parent
    )


def ghost_button(
    text: str,
    *,
    enabled: bool = True,
    tooltip: str | None = None,
    icon: QIcon | None = None,
    parent: QWidget | None = None,
) -> QPushButton:
    return _make(
        text, "GhostButton", enabled=enabled, tooltip=tooltip, icon=icon, parent=parent
    )


def danger_button(
    text: str,
    *,
    enabled: bool = True,
    tooltip: str | None = None,
    icon: QIcon | None = None,
    parent: QWidget | None = None,
) -> QPushButton:
    return _make(
        text, "DangerButton", enabled=enabled, tooltip=tooltip, icon=icon, parent=parent
    )
