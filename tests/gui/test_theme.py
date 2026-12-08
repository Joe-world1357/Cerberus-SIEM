"""Design-token theme switching (FR-P1-007)."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QIcon, QPalette

from cerberus.domain.enums import Severity
from cerberus.ui.theme.icons import make_icon, make_nav_icon
from cerberus.ui.theme.manager import ThemeManager
from cerberus.ui.theme.styles import build_stylesheet
from cerberus.ui.theme.tokens import DARK, LIGHT, SPACING, THEMES


def test_both_themes_are_registered() -> None:
    assert THEMES == {"dark": DARK, "light": LIGHT}
    assert DARK.other is LIGHT
    assert LIGHT.other is DARK


def test_theme_palette_is_complete() -> None:
    for theme in (DARK, LIGHT):
        assert theme.background.startswith("#")
        assert theme.text != theme.background
        assert theme.accent != theme.text
        for severity in Severity:
            assert theme.severity_color(severity).startswith("#")


def test_severity_colors_are_distinct() -> None:
    colors = {DARK.severity_color(severity) for severity in Severity}
    assert len(colors) == len(list(Severity))


def test_spacing_scale_is_ordered() -> None:
    values = list(SPACING.values())
    assert values == sorted(values)
    assert len(set(values)) == len(values)


def test_stylesheet_contains_core_selectors() -> None:
    sheet = build_stylesheet(DARK)
    for selector in (
        "QFrame#Sidebar",
        "QPushButton#NavItem:checked",
        "QFrame#Card",
        "QPushButton#PrimaryButton",
        "QTableWidget",
        "QFrame#StatePanel",
        "QLabel#SeverityBadge[severity=\"critical\"]",
        "QLabel#VerdictBadge[verdict=\"malicious\"]",
    ):
        assert selector in sheet
    assert DARK.background in sheet


def test_stylesheet_differs_between_themes() -> None:
    assert build_stylesheet(DARK) != build_stylesheet(LIGHT)


def test_theme_manager_applies_and_announces_change(qtbot, qapp) -> None:
    manager = ThemeManager(qapp, DARK)
    assert manager.current is DARK

    with qtbot.waitSignal(manager.themeChanged, timeout=500) as blocker:
        manager.set_theme("light")

    assert manager.current is LIGHT
    assert blocker.args == [LIGHT]
    assert LIGHT.background in qapp.styleSheet()
    palette = qapp.palette()
    assert palette.color(QPalette.ColorRole.Window).name() == LIGHT.background


def test_theme_manager_toggle_round_trip(qapp) -> None:
    manager = ThemeManager(qapp, DARK)
    assert manager.toggle() is LIGHT
    assert manager.toggle() is DARK


def test_theme_manager_rejects_unknown_name(qapp) -> None:
    manager = ThemeManager(qapp, DARK)
    with pytest.raises(KeyError):
        manager.set_theme("solarized")


def test_icons_render_for_every_navigation_key(qapp) -> None:
    names = (
        "dashboard",
        "log",
        "scanner",
        "alerts",
        "investigation",
        "activity",
        "quarantine",
        "reports",
        "settings",
        "refresh",
        "plus",
        "filter",
        "export",
        "copy",
        "trash",
        "chevron",
        "alert",
        "clock",
        "database",
    )
    for name in names:
        icon = make_icon(name, DARK.text_muted, 16)
        assert isinstance(icon, QIcon)
        assert not icon.isNull()
        assert not icon.pixmap(16, 16).isNull()


def test_nav_icon_has_an_active_state(qapp) -> None:
    icon = make_nav_icon("dashboard", DARK)
    assert not icon.isNull()
    assert not icon.pixmap(16, 16, QIcon.Mode.Normal, QIcon.State.On).isNull()
