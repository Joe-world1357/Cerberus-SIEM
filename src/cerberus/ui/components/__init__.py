"""Reusable presentation components (FR-P1-004)."""

from __future__ import annotations

from .badges import SeverityBadge, StatusBadge, StatusPill, StreamPill, VerdictBadge
from .buttons import danger_button, ghost_button, primary_button, secondary_button
from .dialogs import ConfirmDialog, MessageDialog
from .dropzone import DropZone
from .empty import EmptyState
from .filters import FilterBar
from .layout import Card, DetailField, Divider, InfoBanner, PageHeader
from .metrics import UNAVAILABLE, MetricTile
from .navigation import NAV_SECTIONS, NavSection, Sidebar
from .states import PageState, StateView
from .tables import DataTable
from .toast import Toast, ToastHost

__all__ = [
    "NAV_SECTIONS",
    "UNAVAILABLE",
    "Card",
    "ConfirmDialog",
    "DataTable",
    "DetailField",
    "Divider",
    "DropZone",
    "EmptyState",
    "FilterBar",
    "InfoBanner",
    "MessageDialog",
    "MetricTile",
    "NavSection",
    "PageHeader",
    "PageState",
    "SeverityBadge",
    "Sidebar",
    "StateView",
    "StatusBadge",
    "StatusPill",
    "StreamPill",
    "Toast",
    "ToastHost",
    "VerdictBadge",
    "danger_button",
    "ghost_button",
    "primary_button",
    "secondary_button",
]
