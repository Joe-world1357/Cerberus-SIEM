"""Shared page scaffold (FR-P1-002, FR-P1-005, FR-P2-007)."""

from __future__ import annotations

from PySide6.QtWidgets import QLayout, QVBoxLayout, QWidget

from ...application.container import ApplicationContext
from ...application.services import CerberusService
from ..components.layout import InfoBanner, PageHeader
from ..components.states import PageState, StateView
from ..theme.tokens import SPACING


class BasePage(QWidget):
    """Common page title, body layout, service context, and state helpers."""

    page_key = ""

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        parent: QWidget | None = None,
        *,
        context: ApplicationContext | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName(f"Page_{self.page_key or title.lower().replace(' ', '_')}")
        self.context = context

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 28)
        root.setSpacing(SPACING["lg"])

        self.header = PageHeader(title, subtitle)
        root.addWidget(self.header)

        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(SPACING["lg"])
        root.addLayout(self.body, 1)

        self._banner: InfoBanner | None = None

    @property
    def services(self) -> CerberusService | None:
        return None if self.context is None else self.context.services

    @property
    def context_error(self) -> str | None:
        return None if self.context is None else self.context.error

    def add_banner(self, message: str, kind: str = "warning") -> InfoBanner:
        banner = InfoBanner(message, kind)
        self.body.addWidget(banner)
        self._banner = banner
        return banner

    def add_widget(self, widget: QWidget, stretch: int = 0) -> QWidget:
        self.body.addWidget(widget, stretch)
        return widget

    def add_layout(self, layout: QLayout) -> None:
        self.body.addLayout(layout)

    def make_state(
        self,
        content: QWidget,
        *,
        state: PageState = PageState.EMPTY,
        title: str = "Nothing to show",
        message: str = "No data is available.",
    ) -> StateView:
        view = StateView(content)
        view.set_state(state, title, message)
        self.body.addWidget(view, 1)
        return view

    def refresh(self) -> None:
        """Re-read data from the application services. Pages override this."""

    def show_database_error(self, state_view: StateView) -> None:
        message = self.context_error or "The local database is unavailable."
        state_view.show_error("Local database unavailable", message)
