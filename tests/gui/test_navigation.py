"""Navigation shell behaviour (FR-P1-002, FR-P1-005)."""

from __future__ import annotations

from PySide6.QtGui import QShortcut

from cerberus.ui.components.navigation import NAV_SECTIONS
from cerberus.ui.main_window import PAGE_ORDER


def test_sidebar_exposes_all_nine_destinations(window) -> None:
    keys = {key for section in NAV_SECTIONS for key, _label in section.items}
    assert keys == {key for key, _title in PAGE_ORDER}
    assert set(window.sidebar.buttons) == keys


def test_sidebar_buttons_are_checkable_and_accessible(window) -> None:
    for key, button in window.sidebar.buttons.items():
        assert button.isCheckable()
        assert button.accessibleName()
        assert key in window.sidebar.buttons


def test_navigate_switches_page_and_marks_active(window) -> None:
    for key, title in PAGE_ORDER:
        window.navigate(key)
        assert window.current_page_key == key
        assert window.sidebar.buttons[key].isChecked()
        assert title in window.location_label.text()
        assert window.windowTitle().endswith(title)


def test_navigate_rejects_unknown_page(window) -> None:
    import pytest

    with pytest.raises(KeyError, match="unknown page"):
        window.navigate("not-a-page")


def test_keyboard_shortcuts_cover_every_page(window) -> None:
    shortcuts = window.findChildren(QShortcut)
    sequences = {shortcut.key().toString() for shortcut in shortcuts}
    expected = {f"Ctrl+{position}" for position in range(1, len(PAGE_ORDER) + 1)}
    assert expected <= sequences


def test_navigation_does_not_require_rebuilding(window) -> None:
    window.navigate("reports")
    fingerprint = id(window.pages["reports"])
    window.navigate("dashboard")
    window.navigate("reports")
    assert id(window.pages["reports"]) == fingerprint
