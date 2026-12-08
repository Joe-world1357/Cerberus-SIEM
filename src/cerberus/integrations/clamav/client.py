"""ClamAV command-line adapter (ADR-009, FR-P3-005).

ClamAV is invoked without a shell and with an explicit argument list. Exit codes are
mapped deliberately: ``0`` is clean, ``1`` is a detection (parsed for its signature name),
and anything else is an error - never a clean verdict. The adapter never raises for
expected engine failures; it returns an :class:`EngineDetection`.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ...contracts.types import ComponentHealth, EngineDetection
from ...domain.enums import FileVerdict, HealthStatus

ENGINE_NAME = "ClamAV"
DETECTION_SOURCE = "clamav"
DEFAULT_TIMEOUT_SECONDS = 300.0
CANDIDATE_BINARIES = ("clamdscan", "clamscan")


class ClamAvClient:
    """Structural implementation of ``cerberus.application.scanner.EngineClient``."""

    def __init__(
        self,
        binary: Path | str | None = None,
        *,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._binary = Path(binary) if binary is not None else None
        self._timeout = timeout

    # ------------------------------------------------------------------ contract

    def name(self) -> str:
        return ENGINE_NAME

    def health(self) -> ComponentHealth:
        binary = self._binary_path()
        if binary is None:
            return ComponentHealth(
                component=ENGINE_NAME,
                status=HealthStatus.UNAVAILABLE,
                detail=(
                    "ClamAV is not installed (clamscan/clamdscan was not found on PATH)"
                ),
            )
        try:
            completed = subprocess.run(  # noqa: S603 - fixed argv, absolute binary, no shell
                [str(binary), "--version"],
                capture_output=True,
                text=True,
                timeout=min(self._timeout, 30.0),
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ComponentHealth(
                component=ENGINE_NAME,
                status=HealthStatus.UNAVAILABLE,
                detail=f"ClamAV could not be executed: {exc}",
            )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout).strip()
            return ComponentHealth(
                component=ENGINE_NAME,
                status=HealthStatus.DEGRADED,
                detail=detail or f"ClamAV exited with status {completed.returncode}",
            )
        version = (completed.stdout or completed.stderr).strip().splitlines()
        return ComponentHealth(
            component=ENGINE_NAME,
            status=HealthStatus.HEALTHY,
            detail=version[0] if version else "ClamAV available",
        )

    def scan_file(self, path: Path) -> EngineDetection:
        binary = self._binary_path()
        if binary is None:
            return EngineDetection(
                verdict=FileVerdict.SCAN_ERROR,
                detection_source=DETECTION_SOURCE,
                error="ClamAV is not installed; the file was not scanned",
            )
        try:
            completed = subprocess.run(  # noqa: S603 - fixed argv, absolute binary, no shell
                [str(binary), "--no-summary", str(path)],
                capture_output=True,
                text=True,
                timeout=self._timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return EngineDetection(
                verdict=FileVerdict.SCAN_ERROR,
                detection_source=DETECTION_SOURCE,
                error=f"ClamAV did not finish within {self._timeout:g} seconds",
            )
        except OSError as exc:
            return EngineDetection(
                verdict=FileVerdict.SCAN_ERROR,
                detection_source=DETECTION_SOURCE,
                error=f"ClamAV could not be executed: {exc}",
            )

        output = "\n".join(
            part.strip() for part in (completed.stdout, completed.stderr) if part and part.strip()
        )
        if completed.returncode == 0:
            return EngineDetection(verdict=FileVerdict.CLEAN, detection_source=DETECTION_SOURCE)
        if completed.returncode == 1:
            signature = _detection_name(output)
            if signature is not None:
                return EngineDetection(
                    verdict=FileVerdict.KNOWN_MALICIOUS,
                    detection_name=signature,
                    detection_source=DETECTION_SOURCE,
                )
            return EngineDetection(
                verdict=FileVerdict.INCONCLUSIVE,
                detection_source=DETECTION_SOURCE,
                error=output or "ClamAV reported a detection without a signature name",
            )
        return EngineDetection(
            verdict=FileVerdict.SCAN_ERROR,
            detection_source=DETECTION_SOURCE,
            error=output or f"ClamAV exited with status {completed.returncode}",
        )

    # ------------------------------------------------------------------- helpers

    def _binary_path(self) -> Path | None:
        if self._binary is not None:
            return self._binary if self._binary.is_file() else None
        for candidate in CANDIDATE_BINARIES:
            found = shutil.which(candidate)
            if found:
                return Path(found)
        return None


def _detection_name(output: str) -> str | None:
    """Extract the signature from a ``path: Signature FOUND`` line."""
    for line in output.splitlines():
        stripped = line.strip()
        if not stripped.endswith(" FOUND"):
            continue
        prefix = stripped[: -len(" FOUND")]
        if ": " not in prefix:
            continue
        signature = prefix.rsplit(": ", 1)[1].strip()
        if signature:
            return signature
    return None
