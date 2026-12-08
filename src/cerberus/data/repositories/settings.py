"""Durable configuration store backed by ``app_settings`` (FR-P2-001, FR-P2-006)."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from ...contracts.results import OperationResult
from ..database import Database
from ..models import AppSettingModel
from ..temporal import to_iso, utcnow
from .base import failure_for


class SqliteSettingsRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def get(self, key: str) -> OperationResult[Any | None]:
        if not isinstance(key, str) or not key.strip():
            return OperationResult.failure("validation_error", "key must be non-empty")
        try:
            with self._db.session() as session:
                row = session.get(AppSettingModel, key)
                if row is None:
                    return OperationResult.success(None)
                value = json.loads(row.value)
            return OperationResult.success(value)
        except (SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)

    def set(self, key: str, value: Any) -> OperationResult[None]:
        if not isinstance(key, str) or not key.strip():
            return OperationResult.failure("validation_error", "key must be non-empty")
        try:
            encoded = json.dumps(value, separators=(",", ":"))
        except (TypeError, ValueError) as exc:
            return OperationResult.failure(
                "validation_error", "value is not JSON serializable", detail=str(exc)
            )
        try:
            with self._db.session() as session:
                row = session.get(AppSettingModel, key)
                if row is None:
                    session.add(
                        AppSettingModel(
                            key=key,
                            value=encoded,
                            updated_at=to_iso(utcnow()),
                        )
                    )
                else:
                    row.value = encoded
                    row.updated_at = to_iso(utcnow())
            return OperationResult.success(None)
        except (SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)

    def delete(self, key: str) -> OperationResult[None]:
        try:
            with self._db.session() as session:
                row = session.get(AppSettingModel, key)
                if row is not None:
                    session.delete(row)
            return OperationResult.success(None)
        except (SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)

    def all(self) -> OperationResult[dict[str, Any]]:
        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(AppSettingModel).order_by(AppSettingModel.key)
                ).scalars()
                values: dict[str, Any] = {}
                for row in rows:
                    try:
                        values[row.key] = json.loads(row.value)
                    except (TypeError, ValueError):
                        continue
            return OperationResult.success(values)
        except (SQLAlchemyError, ValueError, TypeError) as exc:
            return failure_for(exc)
