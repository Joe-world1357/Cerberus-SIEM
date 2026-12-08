"""Component interface protocols (FR-P0-003)."""

from __future__ import annotations

from .alert_repository import IAlertRepository
from .detection_engine import IDetectionEngine
from .event_collector import IEventCollector
from .file_scanner import IFileScanner
from .log_parser import ILogParser
from .quarantine_manager import IQuarantineManager
from .report_generator import IReportGenerator
from .reputation_provider import IReputationProvider

__all__ = [
    "IAlertRepository",
    "IDetectionEngine",
    "IEventCollector",
    "IFileScanner",
    "ILogParser",
    "IQuarantineManager",
    "IReportGenerator",
    "IReputationProvider",
]
