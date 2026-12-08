"""Application pages (FR-P1-002)."""

from __future__ import annotations

from .activity import ActivityPage
from .alerts import AlertsPage
from .base import BasePage
from .dashboard import DashboardPage
from .investigations import InvestigationsPage
from .log_analysis import LogAnalysisPage
from .quarantine import QuarantinePage
from .reports import ReportsPage
from .scanning import ScanningPage
from .settings import SettingsPage

__all__ = [
    "ActivityPage",
    "AlertsPage",
    "BasePage",
    "DashboardPage",
    "InvestigationsPage",
    "LogAnalysisPage",
    "QuarantinePage",
    "ReportsPage",
    "ScanningPage",
    "SettingsPage",
]
