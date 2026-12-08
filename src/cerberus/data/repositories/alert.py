"""Security alert repository with evidence links and status history (FR-P2-004/005)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from ...contracts.results import OperationResult
from ...contracts.types import AlertFilter, AlertStatusChange, Page, PageRequest
from ...domain.entities import LogEvent, SecurityAlert
from ...domain.enums import AlertStatus, Severity
from ..models import (
    AlertStatusHistoryModel,
    AuditLogModel,
    LogEventModel,
    SecurityAlertModel,
)
from ..temporal import from_iso, to_iso, utcnow
from .base import SqliteRepository, failure_for
from .event import SqliteEventRepository

_DB_ERRORS = (IntegrityError, SQLAlchemyError, ValueError, TypeError)


def _load_json(value: str) -> dict[str, Any]:
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


class SqliteAlertRepository(SqliteRepository[SecurityAlertModel, SecurityAlert]):
    model = SecurityAlertModel
    order_by = ("created_at", "id")
    order_desc = True

    def __init__(self, database: Any) -> None:
        super().__init__(database)
        self._events = SqliteEventRepository(database)

    def _to_model(self, entity: SecurityAlert) -> SecurityAlertModel:
        return SecurityAlertModel(
            id=entity.id,
            title=entity.title,
            description=entity.description,
            severity=entity.severity.value,
            detection_source=entity.detection_source,
            detection_type=entity.detection_type,
            status=entity.status.value,
            created_at=to_iso(entity.created_at),
            updated_at=to_iso(entity.updated_at),
            evidence=json.dumps(entity.evidence, separators=(",", ":")),
            related_scan_id=entity.related_scan_id,
        )

    def _to_entity(self, row: SecurityAlertModel) -> SecurityAlert:
        return SecurityAlert(
            id=row.id,
            title=row.title,
            description=row.description,
            severity=Severity(row.severity),
            detection_source=row.detection_source,
            detection_type=row.detection_type,
            status=AlertStatus(row.status),
            created_at=from_iso(row.created_at),
            updated_at=from_iso(row.updated_at),
            evidence=_load_json(row.evidence),
            related_event_ids=tuple(event.id for event in row.events),
            related_scan_id=row.related_scan_id,
        )

    def add(self, alert: SecurityAlert) -> OperationResult[SecurityAlert]:
        try:
            with self._db.session() as session:
                events: list[LogEventModel] = []
                for event_id in alert.related_event_ids:
                    event = session.get(LogEventModel, event_id)
                    if event is None:
                        return OperationResult.failure(
                            "invalid_relation", f"event {event_id} does not exist"
                        )
                    events.append(event)
                row = self._to_model(alert)
                row.events = events
                session.add(row)
                session.flush()
                value = self._to_entity(row)
            return OperationResult.success(value)
        except _DB_ERRORS as exc:
            return failure_for(exc)

    def update(self, alert: SecurityAlert) -> OperationResult[SecurityAlert]:
        try:
            with self._db.session() as session:
                existing = session.get(SecurityAlertModel, alert.id)
                if existing is None:
                    return OperationResult.failure("not_found", "the alert does not exist")
                existing.title = alert.title
                existing.description = alert.description
                existing.severity = alert.severity.value
                existing.detection_source = alert.detection_source
                existing.detection_type = alert.detection_type
                existing.status = alert.status.value
                existing.updated_at = to_iso(alert.updated_at)
                existing.evidence = json.dumps(alert.evidence, separators=(",", ":"))
                existing.related_scan_id = alert.related_scan_id
                session.flush()
                value = self._to_entity(existing)
            return OperationResult.success(value)
        except _DB_ERRORS as exc:
            return failure_for(exc)

    def search(
        self,
        filters: AlertFilter,
        page: PageRequest | None = None,
    ) -> OperationResult[Page[SecurityAlert]]:
        request = page if page is not None else PageRequest()
        try:
            with self._db.session() as session:
                conditions: list[ColumnElement[bool]] = []
                if filters.severities:
                    conditions.append(
                        SecurityAlertModel.severity.in_(
                            [severity.value for severity in filters.severities]
                        )
                    )
                if filters.statuses:
                    conditions.append(
                        SecurityAlertModel.status.in_(
                            [status.value for status in filters.statuses]
                        )
                    )
                if filters.detection_sources:
                    conditions.append(
                        SecurityAlertModel.detection_source.in_(
                            list(filters.detection_sources)
                        )
                    )
                if filters.detection_types:
                    conditions.append(
                        SecurityAlertModel.detection_type.in_(list(filters.detection_types))
                    )
                if filters.event_categories:
                    conditions.append(
                        SecurityAlertModel.events.any(
                            LogEventModel.category.in_(list(filters.event_categories))
                        )
                    )
                if filters.created_from is not None:
                    conditions.append(
                        SecurityAlertModel.created_at >= to_iso(filters.created_from)
                    )
                if filters.created_to is not None:
                    conditions.append(
                        SecurityAlertModel.created_at <= to_iso(filters.created_to)
                    )
                if filters.text:
                    pattern = f"%{filters.text.strip()}%"
                    conditions.append(
                        SecurityAlertModel.title.ilike(pattern)
                        | SecurityAlertModel.description.ilike(pattern)
                        | SecurityAlertModel.detection_source.ilike(pattern)
                    )
                total = session.execute(
                    select(func.count())
                    .select_from(SecurityAlertModel)
                    .where(*conditions)
                ).scalar_one()
                statement = (
                    select(SecurityAlertModel)
                    .where(*conditions)
                    .order_by(
                        SecurityAlertModel.created_at.desc(), SecurityAlertModel.id
                    )
                    .offset(request.offset)
                    .limit(request.limit)
                )
                rows = session.execute(statement).scalars().all()
                items = tuple(self._to_entity(row) for row in rows)
            return OperationResult.success(
                Page(items=items, total=int(total), offset=request.offset, limit=request.limit)
            )
        except _DB_ERRORS as exc:
            return failure_for(exc)

    def link_events(
        self,
        alert_id: str,
        event_ids: Sequence[str],
    ) -> OperationResult[None]:
        try:
            with self._db.session() as session:
                alert = session.get(SecurityAlertModel, alert_id)
                if alert is None:
                    return OperationResult.failure("not_found", "the alert does not exist")
                existing = {event.id for event in alert.events}
                for event_id in event_ids:
                    if event_id in existing:
                        continue
                    event = session.get(LogEventModel, event_id)
                    if event is None:
                        return OperationResult.failure(
                            "invalid_relation", f"event {event_id} does not exist"
                        )
                    alert.events.append(event)
                session.flush()
            return OperationResult.success(None)
        except _DB_ERRORS as exc:
            return failure_for(exc)

    def events_for(self, alert_id: str) -> OperationResult[tuple[LogEvent, ...]]:
        try:
            with self._db.session() as session:
                alert = session.get(SecurityAlertModel, alert_id)
                if alert is None:
                    return OperationResult.failure("not_found", "the alert does not exist")
                events = tuple(self._events._to_entity(event) for event in alert.events)
            return OperationResult.success(events)
        except _DB_ERRORS as exc:
            return failure_for(exc)

    def status_history(
        self, alert_id: str
    ) -> OperationResult[tuple[AlertStatusChange, ...]]:
        try:
            with self._db.session() as session:
                rows = (
                    session.execute(
                        select(AlertStatusHistoryModel)
                        .where(AlertStatusHistoryModel.alert_id == alert_id)
                        .order_by(AlertStatusHistoryModel.changed_at)
                    )
                    .scalars()
                    .all()
                )
                changes = tuple(
                    AlertStatusChange(
                        alert_id=row.alert_id,
                        from_status=(
                            None if row.from_status is None else AlertStatus(row.from_status)
                        ),
                        to_status=AlertStatus(row.to_status),
                        changed_at=from_iso(row.changed_at),
                        changed_by=row.changed_by,
                        note=row.note,
                    )
                    for row in rows
                )
            return OperationResult.success(changes)
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def change_status(
        self,
        alert_id: str,
        new_status: AlertStatus,
        *,
        changed_at: datetime,
        changed_by: str = "local-user",
        note: str | None = None,
    ) -> OperationResult[SecurityAlert]:
        try:
            with self._db.session() as session:
                alert = session.get(SecurityAlertModel, alert_id)
                if alert is None:
                    return OperationResult.failure("not_found", "the alert does not exist")
                previous = AlertStatus(alert.status)
                alert.status = new_status.value
                alert.updated_at = to_iso(max(changed_at, from_iso(alert.updated_at)))
                session.add(
                    AlertStatusHistoryModel(
                        id=str(uuid4()),
                        alert_id=alert_id,
                        from_status=previous.value,
                        to_status=new_status.value,
                        changed_at=to_iso(changed_at),
                        changed_by=changed_by,
                        note=note,
                    )
                )
                session.add(
                    AuditLogModel(
                        id=str(uuid4()),
                        entity_type="security_alert",
                        entity_id=alert_id,
                        action="status_change",
                        actor=changed_by,
                        detail=json.dumps(
                            {"from": previous.value, "to": new_status.value, "note": note}
                        ),
                        recorded_at=to_iso(utcnow()),
                    )
                )
                session.flush()
                value = self._to_entity(alert)
            return OperationResult.success(value)
        except _DB_ERRORS as exc:
            return failure_for(exc)

    def severity_counts(self) -> OperationResult[dict[str, int]]:
        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(SecurityAlertModel.severity, func.count()).group_by(
                        SecurityAlertModel.severity
                    )
                ).all()
            return OperationResult.success({str(key): int(value) for key, value in rows})
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def detection_sources(self) -> OperationResult[tuple[str, ...]]:
        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(SecurityAlertModel.detection_source)
                    .distinct()
                    .order_by(SecurityAlertModel.detection_source)
                ).all()
            return OperationResult.success(tuple(str(row[0]) for row in rows))
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)
