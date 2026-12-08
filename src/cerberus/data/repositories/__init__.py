"""SQLite repositories (Phase 2)."""

from __future__ import annotations

from .alert import SqliteAlertRepository
from .audit import SqliteAuditRepository
from .base import SqliteRepository, failure_for
from .event import SqliteEventRepository
from .file import SqliteFileMetadataRepository
from .investigation import SqliteInvestigationRepository
from .quarantine import SqliteQuarantineRepository
from .rule import SqliteRuleRepository
from .scan import SqliteScanRepository
from .settings import SqliteSettingsRepository
from .store import SqliteStore

__all__ = [
    "SqliteAlertRepository",
    "SqliteAuditRepository",
    "SqliteEventRepository",
    "SqliteFileMetadataRepository",
    "SqliteInvestigationRepository",
    "SqliteQuarantineRepository",
    "SqliteRepository",
    "SqliteRuleRepository",
    "SqliteScanRepository",
    "SqliteSettingsRepository",
    "SqliteStore",
    "failure_for",
]
