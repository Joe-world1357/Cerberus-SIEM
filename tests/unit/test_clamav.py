"""ClamAV adapter behaviour (ADR-009, FR-P3-005, FR-P3-006)."""

from __future__ import annotations

from pathlib import Path

import pytest

from cerberus.domain.enums import FileVerdict, HealthStatus
from cerberus.integrations.clamav import ClamAvClient

SCRIPT = """\
#!/bin/sh
if [ "$1" = "--version" ]; then
    echo "ClamAV 1.4.0"
    exit 0
fi
file=""
for arg in "$@"; do
    file="$arg"
done
case "$(basename "$file")" in
    eicar.txt)
        echo "$file: Win.Test.EICAR_HDB-1 FOUND"
        exit 1
        ;;
    broken.txt)
        echo "LibClamAV Error: Can't open file" >&2
        exit 2
        ;;
    weird.txt)
        echo "$file: odd output"
        exit 1
        ;;
    *)
        echo "$file: OK"
        exit 0
        ;;
esac
"""


def _engine(tmp_path: Path, body: str = SCRIPT) -> Path:
    path = tmp_path / "clamscan"
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.mark.unit
def test_clean_file(tmp_path: Path) -> None:
    client = ClamAvClient(_engine(tmp_path))
    target = tmp_path / "clean.txt"
    target.write_text("harmless", encoding="utf-8")

    result = client.scan_file(target)

    assert result.verdict is FileVerdict.CLEAN
    assert result.detection_name is None
    assert result.detection_source == "clamav"


@pytest.mark.unit
def test_detection_reports_signature(tmp_path: Path) -> None:
    client = ClamAvClient(_engine(tmp_path))
    target = tmp_path / "eicar.txt"
    target.write_text("test", encoding="utf-8")

    result = client.scan_file(target)

    assert result.verdict is FileVerdict.KNOWN_MALICIOUS
    assert result.detection_name == "Win.Test.EICAR_HDB-1"
    assert result.detection_source == "clamav"


@pytest.mark.unit
def test_engine_error_is_never_clean(tmp_path: Path) -> None:
    client = ClamAvClient(_engine(tmp_path))
    target = tmp_path / "broken.txt"
    target.write_text("test", encoding="utf-8")

    result = client.scan_file(target)

    assert result.verdict is FileVerdict.SCAN_ERROR
    assert result.error is not None
    assert "Can't open file" in result.error


@pytest.mark.unit
def test_unparseable_detection_is_inconclusive(tmp_path: Path) -> None:
    client = ClamAvClient(_engine(tmp_path))
    target = tmp_path / "weird.txt"
    target.write_text("test", encoding="utf-8")

    result = client.scan_file(target)

    assert result.verdict is FileVerdict.INCONCLUSIVE
    assert result.detection_source == "clamav"


@pytest.mark.unit
def test_missing_binary_is_unavailable_and_scan_error(tmp_path: Path) -> None:
    client = ClamAvClient(tmp_path / "does-not-exist")
    health = client.health()
    assert health.status is HealthStatus.UNAVAILABLE

    result = client.scan_file(tmp_path / "anything.txt")
    assert result.verdict is FileVerdict.SCAN_ERROR
    assert "not installed" in (result.error or "")


@pytest.mark.unit
def test_health_reports_version(tmp_path: Path) -> None:
    client = ClamAvClient(_engine(tmp_path))
    health = client.health()
    assert health.status is HealthStatus.HEALTHY
    assert health.detail == "ClamAV 1.4.0"
    assert client.name() == "ClamAV"


@pytest.mark.unit
def test_health_degrades_on_bad_exit(tmp_path: Path) -> None:
    script = "#!/bin/sh\necho 'database error' >&2\nexit 2\n"
    client = ClamAvClient(_engine(tmp_path, script))
    health = client.health()
    assert health.status is HealthStatus.DEGRADED
    assert "database error" in (health.detail or "")


@pytest.mark.unit
def test_timeout_is_a_scan_error(tmp_path: Path) -> None:
    script = "#!/bin/sh\nsleep 2\nexit 0\n"
    client = ClamAvClient(_engine(tmp_path, script), timeout=0.05)
    target = tmp_path / "slow.txt"
    target.write_text("x", encoding="utf-8")

    result = client.scan_file(target)

    assert result.verdict is FileVerdict.SCAN_ERROR
    assert "did not finish" in (result.error or "")


@pytest.mark.unit
def test_invalid_timeout_rejected() -> None:
    with pytest.raises(ValueError):
        ClamAvClient(timeout=0)


@pytest.mark.unit
def test_binary_on_path_is_discovered(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    engine = _engine(tmp_path)
    monkeypatch.setenv("PATH", f"{engine.parent}:{Path('/usr/bin')}")
    client = ClamAvClient()
    assert client.health().status is HealthStatus.HEALTHY
