"""File metadata repository (FR-P2-003, FR-P2-004)."""

from __future__ import annotations

from sqlalchemy import select

from ...contracts.results import OperationResult
from ...domain.entities import FileMetadata
from ...domain.enums import FileVerdict
from ..models import FileMetadataModel
from ..temporal import optional_from_iso, optional_to_iso
from .base import SqliteRepository, failure_for


class SqliteFileMetadataRepository(SqliteRepository[FileMetadataModel, FileMetadata]):
    model = FileMetadataModel
    order_by = ("file_path", "id")

    def _to_model(self, entity: FileMetadata) -> FileMetadataModel:
        return FileMetadataModel(
            id=entity.id,
            scan_id=entity.scan_id,
            file_path=entity.file_path,
            file_name=entity.file_name,
            file_size=entity.file_size,
            extension=entity.extension,
            modified_at=optional_to_iso(entity.modified_at),
            created_at=optional_to_iso(entity.created_at),
            sha256=entity.sha256,
            scan_status=entity.scan_status.value,
            detection_name=entity.detection_name,
            detection_source=entity.detection_source,
            error_detail=entity.error_detail,
        )

    def _to_entity(self, row: FileMetadataModel) -> FileMetadata:
        return FileMetadata(
            id=row.id,
            scan_id=row.scan_id,
            file_path=row.file_path,
            file_name=row.file_name,
            file_size=row.file_size,
            extension=row.extension,
            modified_at=optional_from_iso(row.modified_at),
            created_at=optional_from_iso(row.created_at),
            sha256=row.sha256,
            scan_status=FileVerdict(row.scan_status),
            detection_name=row.detection_name,
            detection_source=row.detection_source,
            error_detail=row.error_detail,
        )

    def for_scan(self, scan_id: str) -> OperationResult[tuple[FileMetadata, ...]]:
        try:
            with self._db.session() as session:
                rows = (
                    session.execute(
                        select(FileMetadataModel)
                        .where(FileMetadataModel.scan_id == scan_id)
                        .order_by(FileMetadataModel.file_path)
                    )
                    .scalars()
                    .all()
                )
                items = tuple(self._to_entity(row) for row in rows)
            return OperationResult.success(items)
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def find_by_sha256(self, sha256: str) -> OperationResult[tuple[FileMetadata, ...]]:
        try:
            with self._db.session() as session:
                rows = (
                    session.execute(
                        select(FileMetadataModel)
                        .where(FileMetadataModel.sha256 == sha256)
                        .order_by(FileMetadataModel.file_path)
                    )
                    .scalars()
                    .all()
                )
                items = tuple(self._to_entity(row) for row in rows)
            return OperationResult.success(items)
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)
