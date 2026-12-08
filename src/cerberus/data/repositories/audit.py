"""Audit log repository (FR-P2-004, FR-P6-010 groundwork)."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from ...contracts.results import OperationResult
from ...contracts.types import AuditEntry
from ..database import Database
from ..models import AuditLogModel
from ..temporal import from_iso, to_iso
from .base import failure_for


class SqliteAuditRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def record(self, entry: AuditEntry) -> OperationResult[AuditEntry]:
        try:
            with self._db.session() as session:
                session.add(
                    AuditLogModel(
                        id=entry.id,
                        entity_type=entry.entity_type,
                        entity_id=entry.entity_id,
                        action=entry.action,
                        actor=entry.actor,
                        detail=json.dumps(entry.detail, separators=(",", ":")),
                        recorded_at=to_iso(entry.recorded_at),
                    )
                )
            return OperationResult.success(entry)
        except (SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)

    def for_entity(
        self, entity_type: str, entity_id: str
    ) -> OperationResult[tuple[AuditEntry, ...]]:
        try:
            with self._db.session() as session:
                rows = (
                    session.execute(
                        select(AuditLogModel)
                        .where(
                            AuditLogModel.entity_type == entity_type,
                            AuditLogModel.entity_id == entity_id,
                        )
                        .order_by(AuditLogModel.recorded_at)
                    )
                    .scalars()
                    .all()
                )
                entries = tuple(
                    AuditEntry(
                        id=row.id,
                        entity_type=row.entity_type,
                        entity_id=row.entity_id,
                        action=row.action,
                        actor=row.actor,
                        detail=json.loads(row.detail),
                        recorded_at=from_iso(row.recorded_at),
                    )
                    for row in rows
                )
            return OperationResult.success(entries)
        except (SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)
