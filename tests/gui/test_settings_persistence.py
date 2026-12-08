"""Theme persistence and the Settings page (FR-P1-007)."""

from __future__ import annotations

import pytest

from cerberus.ui.pages.settings import SettingsPage
from cerberus.ui.persistence import (
    THEME_KEY,
    about_text,
    load_theme_name,
    save_theme_name,
)


def test_theme_defaults_to_dark(settings) -> None:
    assert load_theme_name(settings) == "dark"


def test_theme_save_and_reload(settings) -> None:
    save_theme_name(settings, "light")
    assert settings.value(THEME_KEY) == "light"
    assert load_theme_name(settings) == "light"


def test_theme_save_rejects_unknown_names(settings) -> None:
    with pytest.raises(ValueError, match=r"dark.*light"):
        save_theme_name(settings, "solarized")


def test_invalid_stored_theme_falls_back_to_dark(settings) -> None:
    settings.setValue(THEME_KEY, "solarized")
    assert load_theme_name(settings) == "dark"


def test_settings_combo_changes_theme_and_persists(window, theme_manager, settings) -> None:
    window.navigate("settings")
    page = window.pages["settings"]
    assert isinstance(page, SettingsPage)

    light_index = page.theme_combo.findData("light")
    page.theme_combo.setCurrentIndex(light_index)

    assert theme_manager.current.name == "light"
    assert settings.value(THEME_KEY) == "light"


def test_external_theme_change_updates_combo(window, theme_manager) -> None:
    window.navigate("settings")
    page = window.pages["settings"]
    assert isinstance(page, SettingsPage)

    theme_manager.set_theme("light")
    assert page.theme_combo.currentData() == "light"
    theme_manager.set_theme("dark")
    assert page.theme_combo.currentData() == "dark"


def test_header_toggle_persists_theme(window, settings) -> None:
    assert window.theme_manager.current.name == "dark"
    window.theme_button.click()
    assert window.theme_manager.current.name == "light"
    assert settings.value(THEME_KEY) == "light"
    window.theme_button.click()
    assert settings.value(THEME_KEY) == "dark"


def test_about_text_reports_version() -> None:
    assert about_text().startswith("Cerberus ")
