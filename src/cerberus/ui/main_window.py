"""Main application window (FR-P1-001, FR-P1-002, FR-P1-005)."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QSettings, Qt
from PySide6.QtGui import QCloseEvent, QKeySequence, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..application.container import ApplicationContext
from .components.badges import StatusPill, StreamPill
from .components.buttons import ghost_button
from .components.navigation import Sidebar
from .components.toast import ToastHost
from .pages import (
    ActivityPage,
    AlertsPage,
    BasePage,
    DashboardPage,
    InvestigationsPage,
    LogAnalysisPage,
    QuarantinePage,
    ReportsPage,
    ScanningPage,
    SettingsPage,
)
from .persistence import (
    GEOMETRY_KEY,
    STATE_KEY,
    default_settings,
    save_theme_name,
)
from .theme.manager import ThemeManager

PAGE_ORDER: tuple[tuple[str, str], ...] = (
    ("dashboard", "Dashboard"),
    ("scanning", "File Scanning"),
    ("alerts", "Alerts"),
    ("activity", "Activity"),
    ("log_analysis", "Log Analysis"),
    ("investigations", "Investigations"),
    ("quarantine", "Quarantine"),
    ("reports", "Reports"),
    ("settings", "Settings"),
)


class MainWindow(QMainWindow):
    """Navigation shell hosting the nine required sections."""

    def __init__(
        self,
        theme_manager: ThemeManager,
        settings: QSettings | None = None,
        context: ApplicationContext | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme_manager = theme_manager
        self._settings = settings if settings is not None else default_settings()
        self._context = context
        self._index_by_key: dict[str, int] = {}

        self.setWindowTitle("Cerberus \u2014 Security Operations")
        self.setMinimumSize(1024, 680)
        self.resize(1320, 860)

        self.pages: dict[str, BasePage] = self._build_pages()

        root = QWidget()
        root.setObjectName("AppRoot")
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.sidebar = Sidebar(theme=self._theme_manager.current)
        self.sidebar.navigationRequested.connect(self.navigate)
        root_layout.addWidget(self.sidebar)

        content = QWidget()
        content.setObjectName("ContentPane")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        content_layout.addWidget(self._build_top_bar())

        self.stack = QStackedWidget()
        for key, _title in PAGE_ORDER:
            page = self.pages[key]
            scroll = QScrollArea()
            scroll.setObjectName("PageScroll")
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAlwaysOff
            )
            scroll.setWidget(page)
            self._index_by_key[key] = self.stack.addWidget(scroll)
        content_layout.addWidget(self.stack, 1)

        root_layout.addWidget(content, 1)
        self.setCentralWidget(root)

        self.toast_host = ToastHost(self.centralWidget())
        self.toast_host.setFixedWidth(430)
        self.toast_host.setFixedHeight(280)

        self._install_shortcuts()
        self._theme_manager.themeChanged.connect(self._sync_theme_button)
        self._theme_manager.themeChanged.connect(self.sidebar.apply_theme)
        self._sync_theme_button(self._theme_manager.current)

        self._restore_window_state()
        self.navigate("dashboard")

    # ------------------------------------------------------------------- building

    def _build_pages(self) -> dict[str, BasePage]:
        context = self._context
        pages: dict[str, BasePage] = {
            "dashboard": DashboardPage(context=context),
            "scanning": ScanningPage(context=context),
            "alerts": AlertsPage(context=context),
            "activity": ActivityPage(context=context),
            "log_analysis": LogAnalysisPage(context=context),
            "investigations": InvestigationsPage(context=context),
            "quarantine": QuarantinePage(context=context),
            "reports": ReportsPage(context=context),
            "settings": SettingsPage(
                self._theme_manager, self._settings, context=context
            ),
        }
        return pages

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(28, 10, 24, 10)
        layout.setSpacing(12)

        self.location_label = QLabel("Cerberus / Dashboard")
        self.location_label.setObjectName("TopBarTitle")
        self.monitoring_pill = StreamPill(
            "Event stream: unavailable", state="unavailable"
        )
        self.environment_pill = StatusPill("Local mode", status="unavailable")
        self.environment_pill.setToolTip(
            "This build runs entirely on this machine; no services are connected."
        )
        self.theme_button = ghost_button("Switch to light theme")
        self.theme_button.clicked.connect(self._toggle_theme)

        layout.addWidget(self.location_label)
        layout.addStretch(1)
        layout.addWidget(self.monitoring_pill)
        layout.addWidget(self.environment_pill)
        layout.addWidget(self.theme_button)
        return bar

    def _install_shortcuts(self) -> None:
        self._shortcuts: list[QShortcut] = []
        for position, (key, _title) in enumerate(PAGE_ORDER, start=1):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{position}"), self)
            shortcut.activated.connect(
                lambda page_key=key: self.navigate(page_key)
            )
            self._shortcuts.append(shortcut)

    # ------------------------------------------------------------------ navigation

    @property
    def theme_manager(self) -> ThemeManager:
        return self._theme_manager

    @property
    def current_page_key(self) -> str:
        index = self.stack.currentIndex()
        for key, page_index in self._index_by_key.items():
            if page_index == index:
                return key
        return ""

    @property
    def current_page(self) -> BasePage:
        return self.pages[self.current_page_key]

    def navigate(self, key: str) -> None:
        if key not in self._index_by_key:
            raise KeyError(f"unknown page: {key}")
        self.stack.setCurrentIndex(self._index_by_key[key])
        self.sidebar.set_active(key)
        title = dict(PAGE_ORDER)[key]
        self.location_label.setText(f"Cerberus / {title}")
        self.setWindowTitle(f"Cerberus \u2014 {title}")
        page = self.pages[key]
        page.refresh()
        self._sync_status_pills()

    def _sync_status_pills(self) -> None:
        context = self._context
        if context is not None and context.ready:
            self.monitoring_pill.set_state("unavailable", "Event stream: later phase")
            self.environment_pill.setText("Local database")
            self.environment_pill.set_status("healthy")
        else:
            self.monitoring_pill.set_state("unavailable", "Event stream: unavailable")
            self.environment_pill.setText("Database unavailable")
            self.environment_pill.set_status("unavailable")

    # ---------------------------------------------------------------------- theme

    def _toggle_theme(self) -> None:
        theme = self._theme_manager.toggle()
        save_theme_name(self._settings, theme.name)

    def _sync_theme_button(self, theme: object) -> None:
        name = getattr(theme, "name", "dark")
        target = "light" if name == "dark" else "dark"
        self.theme_button.setText(f"Switch to {target} theme")
        self.theme_button.setToolTip(f"Use the {target} design tokens")

    # --------------------------------------------------------------------- toasts

    def show_toast(self, message: str, kind: str = "info", timeout_ms: int = 6000) -> None:
        self.toast_host.show_toast(message, kind, timeout_ms)

    # -------------------------------------------------------------------- geometry

    def _restore_window_state(self) -> None:
        geometry = self._settings.value(GEOMETRY_KEY)
        if isinstance(geometry, QByteArray):
            self.restoreGeometry(geometry)
        state = self._settings.value(STATE_KEY)
        if isinstance(state, QByteArray):
            self.restoreState(state)

    def closeEvent(self, event: QCloseEvent) -> None:
        for page in self.pages.values():
            shutdown = getattr(page, "shutdown", None)
            if callable(shutdown):
                shutdown()
        self._settings.setValue(GEOMETRY_KEY, self.saveGeometry())
        self._settings.setValue(STATE_KEY, self.saveState())
        self._settings.sync()
        super().closeEvent(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        central = self.centralWidget()
        if central is not None and hasattr(self, "toast_host"):
            rect = central.rect()
            self.toast_host.setGeometry(
                rect.width() - 448,
                rect.height() - 298,
                430,
                280,
            )
            self.toast_host.raise_()


def active_application() -> QApplication:
    """Return the running application or raise a clear error."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        raise RuntimeError("a QApplication must be created before the main window")
    return app
