"""Detection rule repository (FR-P2-003, FR-P2-004)."""

from __future__ import annotations

import json

from sqlalchemy import func, select

from ...contracts.results import OperationResult
from ...domain.entities import DetectionRule
from ...domain.enums import Severity
from ..models import DetectionRuleModel
from ..temporal import to_iso, utcnow
from .base import SqliteRepository, failure_for


class SqliteRuleRepository(SqliteRepository[DetectionRuleModel, DetectionRule]):
    model = DetectionRuleModel
    order_by = ("name", "id")

    def _to_model(self, entity: DetectionRule) -> DetectionRuleModel:
        now = to_iso(utcnow())
        return DetectionRuleModel(
            id=entity.id,
            name=entity.name,
            description=entity.description,
            rule_type=entity.rule_type,
            severity=entity.severity.value,
            enabled=1 if entity.enabled else 0,
            definition=json.dumps(entity.definition, separators=(",", ":")),
            version=entity.version,
            created_at=now,
            updated_at=now,
        )

    def _to_entity(self, row: DetectionRuleModel) -> DetectionRule:
        try:
            definition = json.loads(row.definition)
        except (TypeError, ValueError):
            definition = {}
        return DetectionRule(
            id=row.id,
            name=row.name,
            description=row.description,
            rule_type=row.rule_type,
            severity=Severity(row.severity),
            enabled=bool(row.enabled),
            definition=definition if isinstance(definition, dict) else {},
            version=row.version,
        )

    def update(self, entity: DetectionRule) -> OperationResult[DetectionRule]:
        try:
            with self._db.session() as session:
                row = session.get(DetectionRuleModel, entity.id)
                if row is None:
                    return OperationResult.failure("not_found", "the rule does not exist")
                row.name = entity.name
                row.description = entity.description
                row.rule_type = entity.rule_type
                row.severity = entity.severity.value
                row.enabled = 1 if entity.enabled else 0
                row.definition = json.dumps(entity.definition, separators=(",", ":"))
                row.version = entity.version
                row.updated_at = to_iso(utcnow())
                session.flush()
                value = self._to_entity(row)
            return OperationResult.success(value)
        except (ValueError, TypeError) as exc:
            return failure_for(exc)

    def enabled(self) -> OperationResult[tuple[DetectionRule, ...]]:
        try:
            with self._db.session() as session:
                rows = (
                    session.execute(
                        select(DetectionRuleModel)
                        .where(DetectionRuleModel.enabled == 1)
                        .order_by(DetectionRuleModel.name)
                    )
                    .scalars()
                    .all()
                )
                items = tuple(self._to_entity(row) for row in rows)
            return OperationResult.success(items)
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)

    def enabled_count(self) -> OperationResult[int]:
        try:
            with self._db.session() as session:
                total = session.execute(
                    select(func.count())
                    .select_from(DetectionRuleModel)
                    .where(DetectionRuleModel.enabled == 1)
                ).scalar_one()
            return OperationResult.success(int(total))
        except (ValueError, TypeError) as exc:  # pragma: no cover - defensive
            return failure_for(exc)
