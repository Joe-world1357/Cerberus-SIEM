"""Quarantine record repository (FR-P2-004)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select

from ...contracts.results import OperationResult
from ...contracts.types import Page, PageRequest
from ...domain.entities import QuarantineRecord
from ...domain.enums import QuarantineStatus
from ..models import QuarantineRecordModel
from ..temporal import from_iso, to_iso
from .base import SqliteRepository, failure_for


class SqliteQuarantineRepository(
    SqliteRepository[QuarantineRecordModel, QuarantineRecord]
):
    model = QuarantineRecordModel
    order_by = ("quarantine_time", "id")
    order_desc = True

    def _to_model(self, entity: QuarantineRecord) -> QuarantineRecordModel:
        return QuarantineRecordModel(
            id=entity.id,
            original_path=entity.original_path,
            stored_path=entity.stored_path,
            sha256=entity.sha256,
            original_permissions=entity.original_permissions,
            quarantine_time=to_iso(entity.quarantine_time),
            status=entity.status.value,
            related_alert_id=entity.related_alert_id,
        )

    def _to_entity(self, row: QuarantineRecordModel) -> QuarantineRecord:
        return QuarantineRecord(
            id=row.id,
            original_path=row.original_path,
            stored_path=row.stored_path,
            sha256=row.sha256,
            original_permissions=row.original_permissions,
            quarantine_time=from_iso(row.quarantine_time),
            status=QuarantineStatus(row.status),
            related_alert_id=row.related_alert_id,
        )

    def search(
        self,
        statuses: Sequence[QuarantineStatus] = (),
        page: PageRequest | None = None,
    ) -> OperationResult[Page[QuarantineRecord]]:
        request = page if page is not None else PageRequest()
        try:
            with self._db.session() as session:
                conditions = []
                if statuses:
                    conditions.append(
                        QuarantineRecordModel.status.in_(
                            [status.value for status in statuses]
                        )
                    )
                total = session.execute(
                    select(func.count())
                    .select_from(QuarantineRecordModel)
                    .where(*conditions)
                ).scalar_one()
                rows = (
                    session.execute(
                        select(QuarantineRecordModel)
                        .where(*conditions)
                        .order_by(
                            QuarantineRecordModel.quarantine_time.desc(),
                            QuarantineRecordModel.id,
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
