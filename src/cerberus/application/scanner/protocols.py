"""Low-level engine boundary used by the local scanner.

The concrete ClamAV adapter lives in ``cerberus.integrations.clamav``. Keeping this
protocol in the application layer lets the composition root inject the adapter without
the application importing ``cerberus.integrations``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from ...contracts.types import ComponentHealth, EngineDetection


class EngineClient(Protocol):
    def name(self) -> str:
        """Stable engine identifier, e.g. ``clamav``."""
        ...

    def health(self) -> ComponentHealth:
        """Report availability and version information."""
        ...

    def scan_file(self, path: Path) -> EngineDetection:
        """Classify one file. Implementations must not raise for expected errors."""
        ...
