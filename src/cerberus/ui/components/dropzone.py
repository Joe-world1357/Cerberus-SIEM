"""File drop target used by the scanner page.

Dropping a file only fills the path field. It does not scan, copy, or read the file;
the Phase 3 engine owns all file access.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
)
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from ..theme.icons import make_icon
from ..theme.tokens import SPACING


class DropZone(QFrame):
    """A dashed target that reports a dropped local path."""

    pathDropped = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(132)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(SPACING["xs"])
        layout.addStretch(1)

        icon = QLabel()
        icon.setObjectName("EmptyStateIcon")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(make_icon("scanner", "#2f6df6", 26).pixmap(26, 26))

        title = QLabel("Drop a file or folder here")
        title.setObjectName("DropZoneTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        hint = QLabel("Selection is stored; scanning stays disabled until Phase 3")
        hint.setObjectName("DropZoneHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setWordWrap(True)

        layout.addWidget(icon)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addStretch(1)

    # ------------------------------------------------------------------ drag/drop

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._has_local_file(event):
            self.setProperty("dragging", "true")
            self._repolish()
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if self._has_local_file(event):
            event.acceptProposedAction()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self.setProperty("dragging", "false")
        self._repolish()

    def dropEvent(self, event: QDropEvent) -> None:
        self.setProperty("dragging", "false")
        self._repolish()
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self.pathDropped.emit(Path(url.toLocalFile()).as_posix())
                event.acceptProposedAction()
                return

    @staticmethod
    def _has_local_file(event: QDragEnterEvent | QDragMoveEvent) -> bool:
        mime = event.mimeData()
        return mime.hasUrls() and any(url.isLocalFile() for url in mime.urls())

    def _repolish(self) -> None:
        style = self.style()
        style.unpolish(self)
        style.polish(self)
        self.update()
