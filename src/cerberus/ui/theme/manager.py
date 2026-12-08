"""Theme manager for the desktop application."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from .styles import build_stylesheet
from .tokens import DARK, THEMES, Theme


def _apply_palette(app: QApplication, theme: Theme) -> None:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(theme.background))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(theme.text))
    palette.setColor(QPalette.ColorRole.Base, QColor(theme.surface))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(theme.surface_alt))
    palette.setColor(QPalette.ColorRole.Text, QColor(theme.text))
    palette.setColor(QPalette.ColorRole.Button, QColor(theme.surface_alt))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(theme.text))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(theme.selection))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(theme.text))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(theme.surface_raised))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(theme.text))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(theme.text_dim))
    palette.setColor(QPalette.ColorRole.Mid, QColor(theme.border))
    app.setPalette(palette)


class ThemeManager(QObject):
    """Applies a design-token theme to the whole application."""

    themeChanged = Signal(object)

    _APPLIED_PROPERTY = "cerberus.appliedTheme"

    def __init__(self, app: QApplication, theme: Theme = DARK) -> None:
        super().__init__(app)
        self._app = app
        self._theme = theme
        self._apply(theme)

    def _apply(self, theme: Theme) -> None:
        """Apply a theme once per application; repeated managers reuse the sheet."""
        if (
            self._app.property(self._APPLIED_PROPERTY) == theme.name
            and self._app.styleSheet()
        ):
            return
        _apply_palette(self._app, theme)
        self._app.setStyleSheet(build_stylesheet(theme))
        self._app.setProperty(self._APPLIED_PROPERTY, theme.name)

    @property
    def current(self) -> Theme:
        return self._theme

    def set_theme(self, theme: Theme | str) -> None:
        if isinstance(theme, str):
            theme = THEMES[theme]
        self._theme = theme
        _apply_palette(self._app, theme)
        self._app.setStyleSheet(build_stylesheet(theme))
        self._app.setProperty(self._APPLIED_PROPERTY, theme.name)
        for widget in self._app.allWidgets():
            style = widget.style()
            style.unpolish(widget)
            style.polish(widget)
            widget.update()
        self.themeChanged.emit(theme)

    def toggle(self) -> Theme:
        self.set_theme(self._theme.other)
        return self._theme
