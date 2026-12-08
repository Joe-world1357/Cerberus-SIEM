"""Composition root for Cerberus (Phase 2).

Wires configuration, logging, migrations, repositories, and application services into a
single container. Startup never raises to the caller: failures become an explicit
:class:`ApplicationContext` error that the UI renders.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from .application.config import ConfigService
from .application.container import ApplicationContext, HealthSnapshot
from .application.retention import RetentionService
from .application.scanner import LocalFileScanner
from .application.scanning import ScanService
from .application.services import CerberusService
from .data.database import Database
from .data.migrations import MigrationError, MigrationOutcome, StartupStatus, upgrade_database
from .data.paths import AppPaths
from .data.repositories.store import SqliteStore
from .integrations.clamav import ClamAvClient
from .logging_setup import configure_logging, set_log_level

LOGGER_NAME = "cerberus"


@dataclass
class AppContainer:
    paths: AppPaths
    context: ApplicationContext
    outcome: MigrationOutcome | None = None
    database: Database | None = None
    store: SqliteStore | None = None
    logger: logging.Logger = field(default_factory=lambda: logging.getLogger(LOGGER_NAME))
    retention: RetentionService | None = None

    @property
    def services(self) -> CerberusService | None:
        return self.context.services

    @property
    def config(self) -> ConfigService | None:
        return self.context.config

    @property
    def ready(self) -> bool:
        return self.context.ready

    def close(self) -> None:
        if self.database is not None:
            self.database.dispose()
            self.database = None


def _health(
    db_path: Path,
    schema_version: str | None,
    counts: dict[str, int],
    *,
    ok: bool = True,
    error: str | None = None,
) -> HealthSnapshot:
    return HealthSnapshot(
        db_path=str(db_path),
        schema_version=schema_version,
        table_counts=counts,
        ok=ok,
        error=error,
    )


def build_container(
    paths: AppPaths | None = None,
    *,
    console: bool = False,
    configure_logs: bool = True,
) -> AppContainer:
    """Create the application container, migrating the database when needed."""
    resolved = paths if paths is not None else AppPaths.from_environment()
    logger = logging.getLogger(LOGGER_NAME)

    if configure_logs:
        try:
            logger = configure_logging(resolved.log_file, console=console)
        except OSError:
            logger = logging.getLogger(LOGGER_NAME)
            logger.warning("file logging is unavailable; continuing without it")

    try:
        resolved.ensure()
        outcome = upgrade_database(resolved.db_path, resolved.backup_dir)
        database = Database(resolved.db_path)
        database.apply_file_permissions()
        store = SqliteStore(database)
        config = ConfigService(store.settings)
        try:
            set_log_level(config.log_level())
        except ValueError:
            set_log_level("INFO")

        counts = database.table_counts()
        services = CerberusService(store)
        snapshot = _health(
            resolved.db_path,
            database.schema_version(),
            counts,
        )
        retention = RetentionService(store, config)
        scanner = LocalFileScanner(ClamAvClient())
        scan_service = ScanService(
            store, scanner, exclusions=config.scan_exclusions
        )
        recovery = scan_service.recover_interrupted()
        if recovery.error is not None:
            logger.warning(
                "could not recover interrupted scans",
                extra={
                    "component": "bootstrap",
                    "operation": "scan_recovery",
                    "outcome": "error",
                    "detail": {"error": recovery.error.message},
                },
            )
        context = ApplicationContext(
            services=services,
            config=config,
            health=snapshot,
            retention=retention,
            scan_service=scan_service,
            error=None,
        )
        logger.info(
            "application database ready",
            extra={
                "component": "bootstrap",
                "operation": "startup",
                "outcome": outcome.status.value,
                "detail": {
                    "status": outcome.status.value,
                    "schema_version": snapshot.schema_version,
                    "backup": str(outcome.backup_path) if outcome.backup_path else None,
                },
            },
        )
        return AppContainer(
            paths=resolved,
            context=context,
            outcome=outcome,
            database=database,
            store=store,
            logger=logger,
            retention=retention,
        )
    except (MigrationError, OSError, ValueError) as exc:
        message = str(exc)
        logger.critical(
            "database startup failed",
            extra={
                "component": "bootstrap",
                "operation": "startup",
                "outcome": "error",
                "detail": {"error": message},
            },
        )
        context = ApplicationContext(
            services=None,
            config=None,
            health=_health(
                resolved.db_path,
                None,
                {},
                ok=False,
                error=message,
            ),
            error=message,
        )
        return AppContainer(
            paths=resolved,
            context=context,
            outcome=MigrationOutcome(
                status=StartupStatus.ERROR,
                previous_revision=None,
                current_revision=None,
            ),
            database=None,
            store=None,
            logger=logger,
            retention=None,
        )
