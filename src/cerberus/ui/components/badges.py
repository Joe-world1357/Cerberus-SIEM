"""Severity, health, and stream status indicators."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QWidget

from ...domain.enums import FileVerdict, HealthStatus, Severity


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class SeverityBadge(QLabel):
    """Compact, color-coded severity label used in tables and headers."""

    def __init__(self, severity: Severity, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SeverityBadge")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.set_severity(severity)

    @property
    def severity(self) -> Severity:
        return self._severity

    def set_severity(self, severity: Severity) -> None:
        self._severity = severity
        self.setText(severity.value.upper())
        self.setAccessibleName(f"Severity {severity.value}")
        self.setProperty("severity", severity.value)
        _repolish(self)


class StatusBadge(QLabel):
    """Health/operation status indicator for components and records."""

    def __init__(
        self,
        status: HealthStatus,
        text: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StatusBadge")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.set_status(status, text)

    @property
    def status(self) -> HealthStatus:
        return self._status

    def set_status(self, status: HealthStatus, text: str | None = None) -> None:
        self._status = status
        label = text or status.value.replace("_", " ").title()
        self.setText(label)
        self.setAccessibleName(label)
        self.setProperty("status", status.value)
        _repolish(self)


_VERDICT_TONE: dict[FileVerdict, str] = {
    FileVerdict.KNOWN_MALICIOUS: "malicious",
    FileVerdict.SUSPICIOUS: "suspicious",
    FileVerdict.CLEAN: "clean",
    FileVerdict.INCONCLUSIVE: "unknown",
    FileVerdict.SCAN_ERROR: "error",
    FileVerdict.SKIPPED: "unknown",
}


class VerdictBadge(QLabel):
    """File-verdict badge using the scanner's stable enum values."""

    def __init__(
        self, verdict: FileVerdict, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("VerdictBadge")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.set_verdict(verdict)

    @property
    def verdict(self) -> FileVerdict:
        return self._verdict

    def set_verdict(self, verdict: FileVerdict) -> None:
        self._verdict = verdict
        label = verdict.value.replace("_", " ").upper()
        self.setText(label)
        self.setAccessibleName(f"File verdict {label.lower()}")
        self.setProperty("verdict", _VERDICT_TONE[verdict])
        _repolish(self)


class StatusPill(QLabel):
    """Rounded status summary used in card headers."""

    def __init__(
        self,
        text: str,
        status: str = "unavailable",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setObjectName("StatusPill")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(text)
        self.set_status(status)

    def set_status(self, status: str) -> None:
        self.setProperty("status", status)
        _repolish(self)


class StreamPill(QFrame):
    """Event-stream indicator with a colored dot and a short label."""

    def __init__(
        self,
        text: str = "Event Stream: Unavailable",
        state: str = "unavailable",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StreamPill")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 4, 9, 4)
        layout.setSpacing(6)

        self.dot = QLabel("\u25cf")
        self.dot.setObjectName("StreamDot")
        self.text = QLabel(text)
        self.text.setObjectName("StreamText")
        layout.addWidget(self.dot)
        layout.addWidget(self.text)
        self.set_state(state, text)

    def set_state(self, state: str, text: str | None = None) -> None:
        self.setProperty("state", state)
        self.dot.setProperty("state", state)
        if text is not None:
            self.text.setText(text)
        _repolish(self)
        _repolish(self.dot)
