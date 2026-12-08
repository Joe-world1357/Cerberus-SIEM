"""GUI test fixtures. Qt runs on the offscreen platform in every test run."""

from __future__ import annotations

import os

import pytest
from PySide6.QtCore import QSettings

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from cerberus.bootstrap import AppContainer, build_container
from cerberus.data.paths import AppPaths
from cerberus.ui.main_window import MainWindow
from cerberus.ui.theme.manager import ThemeManager
from cerberus.ui.theme.tokens import DARK


@pytest.fixture
def settings(tmp_path) -> QSettings:
    return QSettings(
        str(tmp_path / "settings.ini"),
        QSettings.Format.IniFormat,
    )


@pytest.fixture
def theme_manager(qapp: QApplication) -> ThemeManager:
    return ThemeManager(qapp, DARK)


@pytest.fixture
def app_paths(tmp_path) -> AppPaths:
    root = tmp_path / "cerberus-state"
    return AppPaths(
        data_dir=root / "data",
        state_dir=root / "state",
        db_path=root / "data" / "cerberus.db",
        backup_dir=root / "data" / "backups",
        log_dir=root / "state" / "logs",
    )


@pytest.fixture
def container(app_paths: AppPaths) -> AppContainer:
    app_container = build_container(app_paths, console=False)
    yield app_container
    app_container.close()


@pytest.fixture
def window(
    qtbot,
    theme_manager: ThemeManager,
    settings: QSettings,
    container: AppContainer,
    qapp: QApplication,
) -> MainWindow:
    main_window = MainWindow(theme_manager, settings, container.context)
    qtbot.addWidget(main_window)
    main_window.show()
    yield main_window
    main_window.close()
    main_window.deleteLater()
    qapp.processEvents()
