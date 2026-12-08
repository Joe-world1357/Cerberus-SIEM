"""Configuration service and opt-in retention tests (FR-P2-006, FR-P2-007)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from cerberus.application.config import (
    DEFAULTS,
    LOG_LEVEL_KEY,
    RETENTION_ENABLED_KEY,
    RETENTION_EVENTS_DAYS_KEY,
    ConfigService,
)
from cerberus.application.retention import RetentionService
from cerberus.data.database import Database
from cerberus.data.migrations import upgrade_database
from cerberus.data.repositories.settings import SqliteSettingsRepository
from cerberus.data.repositories.store import SqliteStore
from cerberus.domain.entities import LogEvent
from cerberus.domain.enums import Severity


@pytest.fixture
def store(tmp_path: Path) -> SqliteStore:
    path = tmp_path / "cerberus.db"
    upgrade_database(path, tmp_path / "backups")
    database = Database(path)
    yield SqliteStore(database)
    database.dispose()


@pytest.fixture
def config(store: SqliteStore) -> ConfigService:
    return ConfigService(store.settings)


def test_defaults_are_returned_for_missing_keys(config: ConfigService) -> None:
    assert config.get(LOG_LEVEL_KEY).unwrap() == "INFO"
    assert config.log_level() == "INFO"
    assert config.retention_enabled() is False
    assert config.retention_days() == DEFAULTS[RETENTION_EVENTS_DAYS_KEY]
    assert config.all().unwrap()[LOG_LEVEL_KEY] == "INFO"


def test_typed_getters_and_setters_persist(config: ConfigService) -> None:
    assert config.set_log_level("debug").ok
    assert config.log_level() == "DEBUG"
    assert config.set_bool(RETENTION_ENABLED_KEY, True).ok
    assert config.retention_enabled() is True
    assert config.set_int(RETENTION_EVENTS_DAYS_KEY, 7).ok
    assert config.retention_days() == 7
    assert config.set_str("custom.key", "value").ok
    assert config.get("custom.key").unwrap() == "value"


def test_invalid_values_are_rejected(config: ConfigService) -> None:
    assert config.set_log_level("verbose").error.code == "validation_error"
    assert config.set_int(RETENTION_EVENTS_DAYS_KEY, -1).error.code == "validation_error"
    assert config.set_str("empty", "").error.code == "validation_error"


def test_garbage_values_fall_back_to_defaults(store: SqliteStore) -> None:
    settings = SqliteSettingsRepository(store.database)
    settings.set(LOG_LEVEL_KEY, 42)
    settings.set(RETENTION_EVENTS_DAYS_KEY, "not-int")
    settings.set(RETENTION_ENABLED_KEY, "yes")
    config = ConfigService(settings)
    assert config.log_level() == "INFO"
    assert config.retention_days() == DEFAULTS[RETENTION_EVENTS_DAYS_KEY]
    assert config.retention_enabled() is False


def test_configuration_survives_restart(tmp_path: Path) -> None:
    path = tmp_path / "cerberus.db"
    upgrade_database(path, tmp_path / "backups")
    database = Database(path)
    config = ConfigService(SqliteSettingsRepository(database))
    assert config.set_log_level("WARNING").ok
    assert config.set_bool(RETENTION_ENABLED_KEY, True).ok
    database.dispose()

    reopened = Database(path)
    try:
        config = ConfigService(SqliteSettingsRepository(reopened))
        assert config.log_level() == "WARNING"
        assert config.retention_enabled() is True
    finally:
        reopened.dispose()


def _event(now: datetime, *, age_days: int) -> LogEvent:
    return LogEvent(
        timestamp=now - timedelta(days=age_days),
        source="journald",
        category="auth",
        event_type="login",
        severity=Severity.LOW,
        message="event",
    )


def test_retention_preview_and_purge_require_opt_in(
    store: SqliteStore, config: ConfigService
) -> None:
    now = datetime(2026, 12, 8, 12, tzinfo=UTC)
    assert store.events.add(_event(now, age_days=40)).ok
    assert store.events.add(_event(now, age_days=1)).ok
    retention = RetentionService(store, config, now=now)

    preview = retention.preview().unwrap()
    assert preview.events_older_than_cutoff == 1
    assert preview.enabled is False

    refused = retention.purge(confirm=False)
    assert refused.error.code == "confirmation_required"
    disabled = retention.purge(confirm=True)
    assert disabled.error.code == "retention_disabled"
    assert store.events.count().unwrap() == 2

    config.set_bool(RETENTION_ENABLED_KEY, True)
    config.set_int(RETENTION_EVENTS_DAYS_KEY, 30)
    deleted = retention.purge(confirm=True)
    assert deleted.ok
    assert deleted.unwrap() == 1
    assert store.events.count().unwrap() == 1
