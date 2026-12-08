"""Search and filter controls with honest disabled states (FR-P1-004)."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from ..theme.tokens import SPACING


class FilterBar(QFrame):
    """Horizontal filter strip.

    Filters are wired to services only when the owning phase provides them. Until
    then they are disabled with a tooltip that names the phase, so the UI never
    pretends a filter is active.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("FilterBar")
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(SPACING["sm"])
        self.search: QLineEdit | None = None
        self.controls: list[QWidget] = []

    def add_search(self, placeholder: str = "Search") -> QLineEdit:
        self.search = QLineEdit()
        self.search.setObjectName("SearchField")
        self.search.setPlaceholderText(placeholder)
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(220)
        self._layout.addWidget(self.search, 1)
        self.controls.append(self.search)
        return self.search

    def add_filter(
        self,
        label: str,
        options: Sequence[str],
        *,
        current: str | None = None,
    ) -> QComboBox:
        wrapper = QWidget()
        row = QHBoxLayout(wrapper)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACING["xs"])

        caption = QLabel(label)
        caption.setObjectName("FieldLabel")
        combo = QComboBox()
        combo.addItems(list(options))
        if current is not None:
            combo.setCurrentText(current)
        combo.setMinimumWidth(120)

        row.addWidget(caption)
        row.addWidget(combo)
        self._layout.addWidget(wrapper)
        self.controls.append(combo)
        return combo

    def set_controls_enabled(self, enabled: bool, reason: str | None = None) -> None:
        for control in self.controls:
            control.setEnabled(enabled)
            if reason:
                control.setToolTip(reason)
