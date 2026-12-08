"""Shared SQLite repository behaviour (FR-P2-004).

Repositories validate inputs, own their transaction boundary, and translate database
failures into explicit :class:`OperationResult` values. Callers never commit.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from ...contracts.results import OperationResult
from ...contracts.types import Page, PageRequest
from ..database import Database
from ..models import Base


def failure_for(exc: BaseException) -> OperationResult[Any]:
    """Map a persistence exception to a stable, non-crashing result."""
    if isinstance(exc, IntegrityError):
        return OperationResult.failure(
            "integrity_error",
            "the record violates a database constraint",
            detail=str(exc.orig),
        )
    if isinstance(exc, (ValueError, TypeError)):
        return OperationResult.failure(
            "validation_error",
            "the record is not valid",
            detail=str(exc),
        )
    return OperationResult.failure(
        "database_error",
        "the local database could not complete the operation",
        detail=str(exc),
        retryable=True,
    )


class SqliteRepository[ModelT: Base, EntityT]:
    """Generic CRUD with pagination and explicit failure values."""

    model: type[ModelT]
    order_by: tuple[str, ...] = ("id",)
    order_desc: bool = False

    def __init__(self, database: Database) -> None:
        self._db = database

    # ------------------------------------------------------------------ mapping

    def _to_model(self, entity: EntityT) -> ModelT:
        raise NotImplementedError

    def _to_entity(self, row: ModelT) -> EntityT:
        raise NotImplementedError

    # --------------------------------------------------------------------- CRUD

    def add(self, entity: EntityT) -> OperationResult[EntityT]:
        try:
            row = self._to_model(entity)
            with self._db.session() as session:
                session.add(row)
                session.flush()
                value = self._to_entity(row)
            return OperationResult.success(value)
        except (IntegrityError, SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)

    def get(self, entity_id: str) -> OperationResult[EntityT | None]:
        if not isinstance(entity_id, str) or not entity_id.strip():
            return OperationResult.failure("validation_error", "id must be a UUID string")
        try:
            with self._db.session() as session:
                row = session.get(self.model, entity_id)
                value = None if row is None else self._to_entity(row)
            return OperationResult.success(value)
        except (SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)

    def list(self, page: PageRequest | None = None) -> OperationResult[Page[EntityT]]:
        request = page if page is not None else PageRequest()
        try:
            with self._db.session() as session:
                total = session.execute(
                    select(func.count()).select_from(self.model)
                ).scalar_one()
                statement = select(self.model)
                for column in self.order_by:
                    attribute = getattr(self.model, column)
                    statement = statement.order_by(
                        attribute.desc() if self.order_desc else attribute
                    )
                statement = statement.offset(request.offset).limit(request.limit)
                rows = session.execute(statement).scalars().all()
                items = tuple(self._to_entity(row) for row in rows)
            return OperationResult.success(
                Page(items=items, total=int(total), offset=request.offset, limit=request.limit)
            )
        except (SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)

    def update(self, entity: EntityT) -> OperationResult[EntityT]:
        try:
            row = self._to_model(entity)
            with self._db.session() as session:
                existing = session.get(self.model, row.id)  # type: ignore[attr-defined]
                if existing is None:
                    return OperationResult.failure("not_found", "the record does not exist")
                session.merge(row)
                session.flush()
                value = self._to_entity(row)
            return OperationResult.success(value)
        except (IntegrityError, SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)

    def delete(self, entity_id: str) -> OperationResult[None]:
        try:
            with self._db.session() as session:
                row = session.get(self.model, entity_id)
                if row is None:
                    return OperationResult.failure("not_found", "the record does not exist")
                session.delete(row)
            return OperationResult.success(None)
        except (IntegrityError, SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)

    def count(self) -> OperationResult[int]:
        try:
            with self._db.session() as session:
                total = session.execute(
                    select(func.count()).select_from(self.model)
                ).scalar_one()
            return OperationResult.success(int(total))
        except SQLAlchemyError as exc:
            return failure_for(exc)
