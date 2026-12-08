"""IDetectionEngine - rule evaluation independent of the presentation layer."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from ...domain.entities import DetectionRule, LogEvent
from ..results import OperationResult
from ..types import DetectionFinding


@runtime_checkable
class IDetectionEngine(Protocol):
    def engine_name(self) -> str:
        """Engine and rule-language version identifier."""
        ...

    def validate_rule(self, rule: DetectionRule) -> OperationResult[None]:
        """Validate a rule definition before it is enabled or persisted."""
        ...

    def evaluate(
        self,
        events: Sequence[LogEvent],
        rules: Sequence[DetectionRule],
    ) -> OperationResult[tuple[DetectionFinding, ...]]:
        """Evaluate enabled rules against normalized events.

        Findings must be deterministic for the same inputs, carry matched event IDs,
        evidence, explanation, and an unambiguous provenance classification.
        """
        ...

    def test_rule(
        self,
        rule: DetectionRule,
        events: Sequence[LogEvent],
    ) -> OperationResult[tuple[DetectionFinding, ...]]:
        """Evaluate one rule against representative sample events (FR-P5-007)."""
        ...
