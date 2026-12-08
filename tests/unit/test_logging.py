"""Structured logging and redaction tests (FR-P2-006)."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest

from cerberus.logging_setup import (
    JsonFormatter,
    configure_logging,
    install_excepthook,
    log_operation,
    operation_logger,
    redact_text,
    redact_value,
    set_log_level,
)


@pytest.mark.unit
def test_redact_text_masks_sensitive_values(tmp_path: Path) -> None:
    home = Path.home()
    text = (
        f"{home}/secret.txt user@example.com "
        "password=hunter2 Bearer abc.def "
        + "a" * 64
    )
    redacted = redact_text(text)
    assert str(home) not in redacted
    assert "user@example.com" not in redacted
    assert "hunter2" not in redacted
    assert "abc.def" not in redacted
    assert "a" * 64 not in redacted
    assert "<email>" in redacted
    assert "<sha256:" in redacted


@pytest.mark.unit
def test_redact_value_is_recursive_and_masks_keys() -> None:
    value = {
        "password": "secret",
        "nested": {"api_key": "key", "ok": "user@example.com"},
        "items": ["user@example.com", Path("/tmp/x")],
    }
    redacted = redact_value(value)
    assert redacted["password"] == "<redacted>"
    assert redacted["nested"]["api_key"] == "<redacted>"
    assert redacted["nested"]["ok"] == "<email>"
    assert redacted["items"][0] == "<email>"


@pytest.mark.unit
def test_json_formatter_emits_structured_fields() -> None:
    record = logging.LogRecord(
        name="cerberus.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="user@example.com did something",
        args=(),
        exc_info=None,
    )
    record.component = "unit"
    record.operation = "run"
    record.outcome = "ok"
    record.detail = {"password": "x", "value": "user@example.com"}
    payload = json.loads(JsonFormatter().format(record))
    assert payload["level"] == "INFO"
    assert payload["component"] == "unit"
    assert payload["operation"] == "run"
    assert payload["message"] == "<email> did something"
    assert payload["detail"] == {"password": "<redacted>", "value": "<email>"}


@pytest.mark.unit
def test_json_formatter_includes_exception() -> None:
    try:
        raise RuntimeError("boom for user@example.com")
    except RuntimeError:
        info = sys.exc_info()
    record = logging.LogRecord(
        name="cerberus.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="failed",
        args=(),
        exc_info=info,
    )
    payload = json.loads(JsonFormatter().format(record))
    assert payload["error"]["type"] == "RuntimeError"
    assert "user@example.com" not in payload["error"]["detail"]


@pytest.mark.unit
def test_configure_logging_writes_json_and_is_idempotent(tmp_path: Path) -> None:
    log_file = tmp_path / "logs" / "cerberus.log"
    logger = configure_logging(log_file, console=True)
    configure_logging(log_file, console=False)
    logger.info("hello user@example.com")
    logging.shutdown()
    lines = [line for line in log_file.read_text(encoding="utf-8").splitlines() if line]
    assert lines
    payload = json.loads(lines[-1])
    assert payload["message"] == "hello <email>"


@pytest.mark.unit
def test_set_log_level_rejects_unknown() -> None:
    set_log_level("debug")
    assert logging.getLogger().level == logging.DEBUG
    with pytest.raises(ValueError):
        set_log_level("verbose")


@pytest.mark.unit
def test_log_operation_and_adapter(tmp_path: Path) -> None:
    log_file = tmp_path / "cerberus.log"
    logger = configure_logging(log_file)
    adapter = operation_logger(logger, "component")
    adapter.info("adapter message")
    log_operation(logger, "component", "start", outcome="ok", detail={"a": 1})
    logging.shutdown()
    payloads = [
        json.loads(line)
        for line in log_file.read_text(encoding="utf-8").splitlines()
        if line
    ]
    assert any(p["component"] == "component" for p in payloads)
    assert any(p["operation"] == "start" for p in payloads)


@pytest.mark.unit
def test_install_excepthook_logs_and_notifies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log_file = tmp_path / "cerberus.log"
    logger = configure_logging(log_file)
    messages: list[str] = []
    monkeypatch.setattr(sys, "excepthook", lambda *args: None)
    install_excepthook(logger, messages.append)
    try:
        raise RuntimeError("uncaught")
    except RuntimeError:
        info = sys.exc_info()
    sys.excepthook(*info)
    logging.shutdown()
    assert messages
    text = log_file.read_text(encoding="utf-8")
    assert "unhandled exception" in text


@pytest.mark.unit
def test_configure_logging_falls_back_without_console(tmp_path: Path) -> None:
    log_file = tmp_path / "cerberus.log"
    configure_logging(log_file, console=False)
    assert logging.getLogger().handlers
    assert logging.getLogger().handlers[-1]._cerberus
