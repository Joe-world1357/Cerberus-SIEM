"""Settings persistence helpers using QSettings."""

from __future__ import annotations

from PySide6.QtCore import QSettings

from .. import __version__

THEME_KEY = "appearance/theme"
GEOMETRY_KEY = "window/geometry"
STATE_KEY = "window/state"


def default_settings() -> QSettings:
    """Return the user-scoped settings object.

    ``QApplication`` must have organization and application names set first; the
    bootstrap does that in :func:`cerberus.ui.app.create_application`.
    """
    settings = QSettings()
    if settings.applicationName() == "":
        settings = QSettings("Cerberus Project", "Cerberus")
    return settings


def load_theme_name(settings: QSettings) -> str:
    value = settings.value(THEME_KEY, "dark")
    if isinstance(value, str) and value in {"dark", "light"}:
        return value
    return "dark"


def save_theme_name(settings: QSettings, name: str) -> None:
    if name not in {"dark", "light"}:
        raise ValueError("theme must be 'dark' or 'light'")
    settings.setValue(THEME_KEY, name)
    settings.sync()


def about_text() -> str:
    return f"Cerberus {__version__}"
