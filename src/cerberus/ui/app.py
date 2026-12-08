"""Qt application bootstrap (FR-P1-001, FR-P2-001)."""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from .. import __version__
from ..application.container import ApplicationContext, ContainerProtocol
from .main_window import MainWindow
from .persistence import default_settings, load_theme_name
from .single_instance import SingleInstanceGuard
from .theme.manager import ThemeManager
from .theme.tokens import THEMES


def create_application(argv: Sequence[str] | None = None) -> QApplication:
    """Create (or return) the single ``QApplication`` with stable metadata."""
    existing = QApplication.instance()
    if existing is None:
        arguments = list(argv) if argv is not None else list(sys.argv)
        app = QApplication(arguments)
    elif isinstance(existing, QApplication):
        app = existing
    else:
        raise RuntimeError("a non-GUI QCoreApplication is already running")

    app.setApplicationName("Cerberus")
    app.setApplicationDisplayName("Cerberus Security Operations")
    app.setOrganizationName("Cerberus Project")
    app.setOrganizationDomain("cerberus.local")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("cerberus")
    return app


def build_main_window(
    app: QApplication,
    context: ApplicationContext | None = None,
) -> MainWindow:
    """Construct the main window with the persisted theme and application context."""
    settings = default_settings()
    theme_name = load_theme_name(settings)
    manager = ThemeManager(app, THEMES[theme_name])
    return MainWindow(manager, settings, context)


def main(
    argv: Sequence[str] | None = None,
    *,
    container_factory: Callable[[], ContainerProtocol] | None = None,
) -> int:
    """Application entry point.

    Returns ``0`` when a second instance detects the running one and exits. The
    composition root is supplied by ``cerberus.__main__`` so the UI package never
    imports the data layer.
    """
    app = create_application(argv)
    guard = SingleInstanceGuard()
    if not guard.acquire():
        sys.stderr.write("Cerberus is already running.\n")
        return 0

    container: ContainerProtocol | None = None
    try:
        context = None
        if container_factory is not None:
            container = container_factory()
            context = container.context
        window = build_main_window(app, context)
        window.show()
        return app.exec()
    finally:
        if container is not None:
            container.close()
        guard.release()


def qt_identity() -> tuple[str, str]:
    """Return the configured application and organization names."""
    return (
        QCoreApplication.applicationName(),
        QCoreApplication.organizationName(),
    )
