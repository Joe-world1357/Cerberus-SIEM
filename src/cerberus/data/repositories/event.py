"""Log event repository (FR-P2-003, FR-P2-004)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, func, select

from ...contracts.results import OperationResult
from ...contracts.types import Page, PageRequest
from ...domain.entities import LogEvent
from ...domain.enums import Severity
from ..models import LogEventModel
from ..temporal import from_iso, to_iso
from .base import SqliteRepository, failure_for


def _load_json(value: str) -> dict[str, Any]:
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


class SqliteEventRepository(SqliteRepository[LogEventModel, LogEvent]):
    model = LogEventModel
    order_by = ("timestamp", "id")
    order_desc = True

    def _to_model(self, entity: LogEvent) -> LogEventModel:
        return LogEventModel(
            id=entity.id,
            timestamp=to_iso(entity.timestamp),
            source=entity.source,
            category=entity.category,
            event_type=entity.event_type,
            severity=entity.severity.value,
            message=entity.message,
            raw_data=entity.raw_data,
            host=entity.host,
            event_metadata=json.dumps(entity.metadata, separators=(",", ":")),
        )

    def _to_entity(self, row: LogEventModel) -> LogEvent:
        return LogEvent(
            id=row.id,
            timestamp=from_iso(row.timestamp),
            source=row.source,
            category=row.category,
            event_type=row.event_type,
            severity=Severity(row.severity),
            message=row.message,
            raw_data=row.raw_data,
            host=row.host,
            metadata=_load_json(row.event_metadata),
        )

    def search(
        self,
        *,
        text: str | None = None,
        severities: Sequence[Severity] = (),
        sources: Sequence[str] = (),
        page: PageRequest | None = None,
    ) -> OperationResult[Page[LogEvent]]:
        request = page if page is not None else PageRequest()
        try:
            with self._db.session() as session:
                conditions: list[ColumnElement[bool]] = []
                if severities:
                    conditions.append(
                        LogEventModel.severity.in_([value.value for value in severities])
                    )
                if sources:
                    conditions.append(LogEventModel.source.in_(list(sources)))
                if text:
                    pattern = f"%{text.strip()}%"
                    conditions.append(
                        LogEventModel.message.ilike(pattern)
                        | LogEventModel.source.ilike(pattern)
                        | LogEventModel.category.ilike(pattern)
                    )
                total = session.execute(
                    select(func.count()).select_from(LogEventModel).where(*conditions)
                ).scalar_one()
                statement = (
                    select(LogEventModel)
                    .where(*conditions)
                    .order_by(LogEventModel.timestamp.desc(), LogEventModel.id)
                    .offset(request.offset)
                    .limit(request.limit)
                )
                rows = session.execute(statement).scalars().all()
                items = tuple(self._to_entity(row) for row in rows)
            return OperationResult.success(
                Page(items=items, total=int(total), offset=request.offset, limit=request.limit)
            )
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def severity_counts(self) -> OperationResult[dict[str, int]]:
        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(LogEventModel.severity, func.count()).group_by(
                        LogEventModel.severity
                    )
                ).all()
            return OperationResult.success({str(key): int(value) for key, value in rows})
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def sources(self) -> OperationResult[tuple[str, ...]]:
        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(LogEventModel.source).distinct().order_by(LogEventModel.source)
                ).all()
            return OperationResult.success(tuple(str(row[0]) for row in rows))
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def count_since(self, since: datetime) -> OperationResult[int]:
        try:
            with self._db.session() as session:
                total = session.execute(
                    select(func.count())
                    .select_from(LogEventModel)
                    .where(LogEventModel.timestamp >= to_iso(since))
                ).scalar_one()
            return OperationResult.success(int(total))
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def count_before(self, before: datetime) -> OperationResult[int]:
        try:
            with self._db.session() as session:
                total = session.execute(
                    select(func.count())
                    .select_from(LogEventModel)
                    .where(LogEventModel.timestamp < to_iso(before))
                ).scalar_one()
            return OperationResult.success(int(total))
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def purge_before(self, before: datetime) -> OperationResult[int]:
        """Delete events older than ``before``; only retention invokes this."""
        try:
            with self._db.session() as session:
                rows = (
                    session.execute(
                        select(LogEventModel).where(
                            LogEventModel.timestamp < to_iso(before)
                        )
                    )
                    .scalars()
                    .all()
                )
                for row in rows:
                    session.delete(row)
            return OperationResult.success(len(rows))
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)
