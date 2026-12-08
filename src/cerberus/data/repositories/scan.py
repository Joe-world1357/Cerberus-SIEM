"""Scan result repository (FR-P2-003, FR-P2-004)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select

from ...contracts.results import OperationResult
from ...contracts.types import Page, PageRequest
from ...domain.entities import ScanResult
from ...domain.enums import ScanStatus, ScanType
from ..models import ScanResultModel
from ..temporal import from_iso, optional_from_iso, optional_to_iso, to_iso
from .base import SqliteRepository, failure_for


class SqliteScanRepository(SqliteRepository[ScanResultModel, ScanResult]):
    model = ScanResultModel
    order_by = ("started_at", "id")
    order_desc = True

    def _to_model(self, entity: ScanResult) -> ScanResultModel:
        return ScanResultModel(
            id=entity.id,
            target_path=entity.target_path,
            scan_type=entity.scan_type.value,
            started_at=to_iso(entity.started_at),
            completed_at=optional_to_iso(entity.completed_at),
            status=entity.status.value,
            files_scanned=entity.files_scanned,
            threats_detected=entity.threats_detected,
            errors_count=entity.errors_count,
            summary=entity.summary,
        )

    def _to_entity(self, row: ScanResultModel) -> ScanResult:
        return ScanResult(
            id=row.id,
            target_path=row.target_path,
            scan_type=ScanType(row.scan_type),
            started_at=from_iso(row.started_at),
            completed_at=optional_from_iso(row.completed_at),
            status=ScanStatus(row.status),
            files_scanned=row.files_scanned,
            threats_detected=row.threats_detected,
            errors_count=row.errors_count,
            summary=row.summary,
        )

    def search(
        self,
        statuses: Sequence[ScanStatus] = (),
        page: PageRequest | None = None,
    ) -> OperationResult[Page[ScanResult]]:
        request = page if page is not None else PageRequest()
        try:
            with self._db.session() as session:
                conditions = []
                if statuses:
                    conditions.append(
                        ScanResultModel.status.in_([status.value for status in statuses])
                    )
                total = session.execute(
                    select(func.count()).select_from(ScanResultModel).where(*conditions)
                ).scalar_one()
                statement = (
                    select(ScanResultModel)
                    .where(*conditions)
                    .order_by(ScanResultModel.started_at.desc())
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
