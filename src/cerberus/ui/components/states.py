"""Page state machine: initial, loading, empty, success, error (FR-P1-006)."""

from __future__ import annotations

from enum import StrEnum

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


class PageState(StrEnum):
    INITIAL = "initial"
    LOADING = "loading"
    EMPTY = "empty"
    SUCCESS = "success"
    ERROR = "error"


_STATE_PRESENTATION: dict[PageState, tuple[str, str, str]] = {
    PageState.INITIAL: ("cerberus", "Ready", "Choose a view or start an operation."),
    PageState.LOADING: ("...", "Loading", "Retrieving local data."),
    PageState.EMPTY: ("-", "Nothing to show", "No records are available yet."),
    PageState.ERROR: ("!", "Something went wrong", "The operation could not complete."),
}


class StateView(QStackedWidget):
    """A reusable stack that renders a page's five mandatory states.

    Pass the real content widget for the success state. The other four states are
    generated placeholders with accessible labels.
    """

    retryRequested = Signal()

    def __init__(
        self,
        content: QWidget | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StateView")
        self._panels: dict[PageState, QWidget] = {}
        self._labels: dict[PageState, tuple[QLabel, QLabel]] = {}
        self._retry_button: QPushButton | None = None
        self._content: QWidget | None = None
        self._current = PageState.INITIAL

        for state in (
            PageState.INITIAL,
            PageState.LOADING,
            PageState.EMPTY,
            PageState.ERROR,
        ):
            panel, title, message = self._make_panel(state)
            self._panels[state] = panel
            self._labels[state] = (title, message)
            self.addWidget(panel)

        self.set_content(content if content is not None else QLabel("Content"))
        self.set_state(PageState.INITIAL)

    @property
    def current_state(self) -> PageState:
        return self._current

    @property
    def content(self) -> QWidget | None:
        return self._content

    def set_content(self, content: QWidget) -> None:
        if self._content is not None:
            self.removeWidget(self._content)
            self._content.deleteLater()
        self._content = content
        self.addWidget(content)
        self._panels[PageState.SUCCESS] = content
        if self._current is PageState.SUCCESS:
            self.setCurrentWidget(content)

    def set_state(
        self,
        state: PageState,
        title: str | None = None,
        message: str | None = None,
    ) -> None:
        state = PageState(state)
        self._current = state
        if state is PageState.SUCCESS:
            if self._content is not None:
                self.setCurrentWidget(self._content)
            return
        widget = self._panels[state]
        _icon, default_title, default_message = _STATE_PRESENTATION[state]
        title_label, message_label = self._labels[state]
        title_label.setText(title or default_title)
        message_label.setText(message or default_message)
        self.setCurrentWidget(widget)

    def show_error(self, title: str, message: str) -> None:
        self.set_state(PageState.ERROR, title, message)

    def show_empty(self, title: str, message: str) -> None:
        self.set_state(PageState.EMPTY, title, message)

    def _make_panel(self, state: PageState) -> tuple[QWidget, QLabel, QLabel]:
        icon, default_title, default_message = _STATE_PRESENTATION[state]
        outer = QWidget()
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addStretch(1)

        frame = QFrame()
        frame.setObjectName("StatePanel")
        frame.setMaximumWidth(560)
        frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        panel_layout = QVBoxLayout(frame)
        panel_layout.setContentsMargins(28, 26, 28, 26)
        panel_layout.setSpacing(8)

        icon_label = QLabel(icon)
        icon_label.setObjectName("StateIcon")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title_label = QLabel(default_title)
        title_label.setObjectName("StateTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setWordWrap(True)

        message_label = QLabel(default_message)
        message_label.setObjectName("StateMessage")
        message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message_label.setWordWrap(True)

        panel_layout.addWidget(icon_label)
        panel_layout.addWidget(title_label)
        panel_layout.addWidget(message_label)

        if state is PageState.LOADING:
            bar = QProgressBar()
            bar.setObjectName("BusyBar")
            bar.setRange(0, 0)
            bar.setTextVisible(False)
            bar.setFixedWidth(180)
            panel_layout.addWidget(bar, 0, Qt.AlignmentFlag.AlignHCenter)

        if state is PageState.ERROR:
            self._retry_button = QPushButton("Retry")
            self._retry_button.setObjectName("SecondaryButton")
            self._retry_button.clicked.connect(self.retryRequested.emit)
            panel_layout.addWidget(
                self._retry_button, 0, Qt.AlignmentFlag.AlignHCenter
            )

        outer_layout.addWidget(frame, 0, Qt.AlignmentFlag.AlignHCenter)
        outer_layout.addStretch(1)
        return outer, title_label, message_label
