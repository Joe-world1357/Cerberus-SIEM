"""Investigation repository with linked evidence (FR-P2-004/005)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select

from ...contracts.results import OperationResult
from ...contracts.types import Page, PageRequest
from ...domain.entities import Investigation, LogEvent, SecurityAlert
from ...domain.enums import InvestigationStatus
from ..models import (
    InvestigationModel,
    LogEventModel,
    SecurityAlertModel,
)
from ..temporal import optional_from_iso, to_iso, utcnow
from .base import SqliteRepository, failure_for
from .event import SqliteEventRepository


class SqliteInvestigationRepository(
    SqliteRepository[InvestigationModel, Investigation]
):
    model = InvestigationModel
    order_by = ("created_at", "id")
    order_desc = True

    def __init__(self, database: Any) -> None:
        super().__init__(database)
        self._events = SqliteEventRepository(database)

    def _to_model(self, entity: Investigation) -> InvestigationModel:
        now = to_iso(utcnow())
        return InvestigationModel(
            id=entity.id,
            title=entity.title,
            description=entity.description,
            status=entity.status.value,
            created_at=to_iso(entity.created_at) if entity.created_at else now,
            updated_at=to_iso(entity.updated_at) if entity.updated_at else now,
        )

    def _to_entity(self, row: InvestigationModel) -> Investigation:
        return Investigation(
            id=row.id,
            title=row.title,
            description=row.description,
            status=InvestigationStatus(row.status),
            created_at=optional_from_iso(row.created_at),
            updated_at=optional_from_iso(row.updated_at),
        )

    def update(self, entity: Investigation) -> OperationResult[Investigation]:
        try:
            with self._db.session() as session:
                row = session.get(InvestigationModel, entity.id)
                if row is None:
                    return OperationResult.failure(
                        "not_found", "the investigation does not exist"
                    )
                row.title = entity.title
                row.description = entity.description
                row.status = entity.status.value
                row.updated_at = to_iso(utcnow())
                session.flush()
                value = self._to_entity(row)
            return OperationResult.success(value)
        except (ValueError, TypeError) as exc:
            return failure_for(exc)

    def search(
        self,
        statuses: Sequence[InvestigationStatus] = (),
        page: PageRequest | None = None,
    ) -> OperationResult[Page[Investigation]]:
        request = page if page is not None else PageRequest()
        try:
            with self._db.session() as session:
                conditions = []
                if statuses:
                    conditions.append(
                        InvestigationModel.status.in_([status.value for status in statuses])
                    )
                total = session.execute(
                    select(func.count())
                    .select_from(InvestigationModel)
                    .where(*conditions)
                ).scalar_one()
                rows = (
                    session.execute(
                        select(InvestigationModel)
                        .where(*conditions)
                        .order_by(
                            InvestigationModel.updated_at.desc(), InvestigationModel.id
                        )
                        .offset(request.offset)
                        .limit(request.limit)
                    )
                    .scalars()
                    .all()
                )
                items = tuple(self._to_entity(row) for row in rows)
            return OperationResult.success(
                Page(items=items, total=int(total), offset=request.offset, limit=request.limit)
            )
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def link_alerts(
        self, investigation_id: str, alert_ids: Sequence[str]
    ) -> OperationResult[None]:
        try:
            with self._db.session() as session:
                row = session.get(InvestigationModel, investigation_id)
                if row is None:
                    return OperationResult.failure(
                        "not_found", "the investigation does not exist"
                    )
                existing = {alert.id for alert in row.alerts}
                for alert_id in alert_ids:
                    if alert_id in existing:
                        continue
                    alert = session.get(SecurityAlertModel, alert_id)
                    if alert is None:
                        return OperationResult.failure(
                            "invalid_relation", f"alert {alert_id} does not exist"
                        )
                    row.alerts.append(alert)
                session.flush()
            return OperationResult.success(None)
        except (ValueError, TypeError) as exc:
            return failure_for(exc)

    def link_events(
        self, investigation_id: str, event_ids: Sequence[str]
    ) -> OperationResult[None]:
        try:
            with self._db.session() as session:
                row = session.get(InvestigationModel, investigation_id)
                if row is None:
                    return OperationResult.failure(
                        "not_found", "the investigation does not exist"
                    )
                existing = {event.id for event in row.events}
                for event_id in event_ids:
                    if event_id in existing:
                        continue
                    event = session.get(LogEventModel, event_id)
                    if event is None:
                        return OperationResult.failure(
                            "invalid_relation", f"event {event_id} does not exist"
                        )
                    row.events.append(event)
                session.flush()
            return OperationResult.success(None)
        except (ValueError, TypeError) as exc:
            return failure_for(exc)

    def alerts_for(
        self, investigation_id: str
    ) -> OperationResult[tuple[SecurityAlert, ...]]:
        from .alert import SqliteAlertRepository

        try:
            with self._db.session() as session:
                row = session.get(InvestigationModel, investigation_id)
                if row is None:
                    return OperationResult.failure(
                        "not_found", "the investigation does not exist"
                    )
                alerts = SqliteAlertRepository(self._db)
                items = tuple(alerts._to_entity(alert) for alert in row.alerts)
            return OperationResult.success(items)
        except (ValueError, TypeError) as exc:
            return failure_for(exc)

    def events_for(
        self, investigation_id: str
    ) -> OperationResult[tuple[LogEvent, ...]]:
        try:
            with self._db.session() as session:
                row = session.get(InvestigationModel, investigation_id)
                if row is None:
                    return OperationResult.failure(
                        "not_found", "the investigation does not exist"
                    )
                items = tuple(self._events._to_entity(event) for event in row.events)
            return OperationResult.success(items)
        except (ValueError, TypeError) as exc:
            return failure_for(exc)
