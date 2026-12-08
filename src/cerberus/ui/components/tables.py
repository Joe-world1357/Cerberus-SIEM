"""Data table with an explicit empty state (FR-P1-004, FR-P1-006)."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..theme.tokens import SPACING


class DataTable(QWidget):
    """A read-only table that shows a real empty state instead of blank rows.

    The widget never inserts placeholder records. Until a data source supplies rows,
    it displays ``empty_title``/``empty_message``.
    """

    def __init__(
        self,
        columns: Sequence[str],
        *,
        empty_title: str = "No records",
        empty_message: str = "No data is available.",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if not columns:
            raise ValueError("columns must not be empty")

        self._columns = tuple(columns)
        self._empty_title = empty_title
        self._empty_message = empty_message

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._stack = QStackedWidget()
        self._stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.table = QTableWidget(0, len(self._columns))
        self.table.setObjectName("DataTable")
        self.table.setHorizontalHeaderLabels([name.upper() for name in self._columns])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSortingEnabled(False)
        self.table.setMinimumHeight(220)

        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        header.setStretchLastSection(True)
        for index in range(len(self._columns)):
            header.setSectionResizeMode(index, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)

        self.empty = QLabel()
        self.empty.setObjectName("TableEmpty")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.empty.setMargin(SPACING["xl"])
        self.set_empty_message(self._empty_title, self._empty_message)

        self._stack.addWidget(self.table)
        self._stack.addWidget(self.empty)
        layout.addWidget(self._stack)
        self._stack.setCurrentWidget(self.empty)

    @property
    def columns(self) -> tuple[str, ...]:
        return self._columns

    @property
    def row_count(self) -> int:
        return self.table.rowCount()

    def set_empty_message(self, title: str, message: str) -> None:
        self._empty_title = title
        self._empty_message = message
        self.empty.setText(f"<b>{title}</b><br>{message}")

    def set_rows(self, rows: Sequence[Sequence[str]]) -> None:
        """Replace the table body with real rows.

        There is intentionally no fallback sample data: an empty sequence shows the
        empty state.
        """
        self.table.setRowCount(0)
        for row_index, row in enumerate(rows):
            if len(row) != len(self._columns):
                raise ValueError(
                    f"row {row_index} has {len(row)} cells, expected {len(self._columns)}"
                )
            self.table.insertRow(row_index)
            for column_index, value in enumerate(row):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(row_index, column_index, item)

        if self.table.rowCount() == 0:
            self._stack.setCurrentWidget(self.empty)
        else:
            self._stack.setCurrentWidget(self.table)

    def clear(self) -> None:
        self.set_rows(())
