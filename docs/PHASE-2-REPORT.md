# Phase 2 Completion Report

**Phase:** 2 - SQLite and Core Application Services
**Date:** 2026-12-08
**Status:** **Approved by the project owner on 2026-12-08.** Phase 3 has not started.
**Prepared by:** Implementation agent, following `Cerberus_SRS.md` Section 17.

---

## 1. Summary

Phase 2 replaces the Phase 1 shell's unavailable data surfaces with a real, local SQLite
database. Startup now resolves XDG paths, creates or migrates the database, configures
structured logging, builds repositories and application services, and hands the Qt shell a
single application container.

The result is functional end to end:

- A missing database is created and migrated to Alembic head automatically.
- An existing database is backed up before a migration and left usable if a migration
  fails.
- Repositories persist all seven SRS entities plus audit and settings data.
- The UI reads counts, alerts, events, scans, investigations, quarantine records, and
  settings from the database, with real empty and error states.
- `python -m cerberus dev-seed --force` explicitly inserts labelled demo rows; normal
  startup never seeds anything.
- Uncaught Python/Qt exceptions are logged and surfaced instead of failing silently.

No scanning, event collection, detection, quarantine action, reporting export, or update
mechanism from Phases 3-8 was added.

---

## 2. Implemented features

### 2.1 SQLite initialization (FR-P2-001)

- Database resolution from `$XDG_DATA_HOME/cerberus/cerberus.db`, falling back to
  `~/.local/share/cerberus/cerberus.db`; `CERBERUS_DB_PATH` overrides the file for
  development and tests.
- Cerberus-owned directories are created with mode `0700`; the database and its `-wal` /
  `-shm` sidecars are tightened to `0600`.
- Every SQLAlchemy connection applies:
  - `PRAGMA foreign_keys = ON`
  - `PRAGMA journal_mode = WAL`
  - `PRAGMA synchronous = NORMAL`
  - `PRAGMA busy_timeout = 5000`
  - `PRAGMA temp_store = MEMORY`
- `check_same_thread=False` allows the Qt process to use the engine without sharing a
  connection; `Database.session()` provides commit/rollback/close semantics per unit of
  work.
- Backups use `VACUUM INTO` and are written next to the database under `backups/`.

### 2.2 Alembic migrations (FR-P2-002)

- `alembic.ini`, `alembic/env.py`, `alembic/script.py.mako`, and revision
  `alembic/versions/0001_initial.py`.
- Revision `0001` executes the reference schema from
  `docs/schema/0001_initial.sql`, embedded verbatim in `src/cerberus/data/schema.py` so it
  works from an installed package.
- The parity test applies `0001` to a temporary database and compares tables, columns,
  declared types, `NOT NULL`/defaults, primary keys, foreign keys and actions, unique and
  check constraints, indexes, and `STRICT` tables against the reference DDL.
- Forward migration on an empty database, idempotent `upgrade head`, safe downgrade, and
  a deliberately failing migration are covered. A failed migration leaves the prior
  database readable and usable.
- Startup refuses an unknown newer revision and refuses a database that contains tables
  but no `alembic_version`, instead of guessing or modifying it.

### 2.3 Core entities and models (FR-P2-003)

SQLAlchemy 2.0 models map every table in the reference schema:

`scan_results`, `file_metadata`, `log_events`, `security_alerts`, `alert_events`,
`alert_files`, `detection_rules`, `investigations`, `investigation_alerts`,
`investigation_events`, `quarantine_records`, `alert_status_history`, `audit_log`,
`app_settings`, and `alembic_version`.

Conventions are preserved from Phase 0: canonical UUIDv4 string primary keys, UTC-aware
timestamps serialized as ISO-8601 `Z`, JSON stored as `TEXT` with `json_valid` checks,
booleans as `0/1`, SHA-256 hexadecimal checks, non-negative counters, ordered timestamps,
and explicit foreign-key delete actions. Domain dataclasses remain the application-facing
shape; repositories translate them to and from ORM rows.

### 2.4 Repositories (FR-P2-004, FR-P2-005)

- Shared `SqliteRepository` with typed generic `add`, `get`, `list`, `update`, `delete`,
  and `count`, pagination through `PageRequest`/`Page`, and consistent `OperationResult`
  error mapping.
- One module per entity: scan, file, event, alert, rule, investigation, quarantine, audit,
  and settings, aggregated by `SqliteStore`.
- Entity queries include:
  - alerts by text/severity/status/time range/detection source, plus status history;
  - events by text/source/category/severity/time range, sources, and severity counts;
  - scans by status and target;
  - files by scan and SHA-256;
  - rules by enabled state and rule type;
  - investigations by status;
  - quarantine by status and related alert.
- Invalid records are rejected explicitly: bad enum values, malformed SHA-256, negative
  counters, `completed_at < started_at`, dangling foreign keys, malformed JSON, duplicate
  IDs, and invalid pagination. Nothing is silently repaired.
- Relationship integrity is enforced by the schema and by repository helpers:

| Relationship | Implementation |
|---|---|
| Events ↔ alerts | `alert_events` junction; both sides validated before linking |
| Scans ↔ files | `file_metadata.scan_id`; deleting a scan cascades to its files |
| Alerts ↔ investigations | `investigation_alerts` junction; both sides validated |
| Alerts ↔ quarantine | `quarantine_records.related_alert_id`; `SET NULL` |
| Investigations ↔ events | `investigation_events` junction; both sides validated |

Tests cover orphan inserts, cascade deletes, duplicate links, and invalid endpoints.

### 2.5 Logging (FR-P2-006)

- Standard-library logging with a rotating JSON-lines file under the XDG state directory
  (`$XDG_STATE_HOME/cerberus/logs/cerberus.log`) and an optional development console
  handler.
- Every record carries `timestamp`, `level`, `logger`, `component`, `operation`,
  `outcome`, `message`, optional `detail`, and structured `error` details for exceptions.
- Redaction masks home paths, SHA-256 values, e-mail addresses, bearer tokens, and
  password/secret/token/API-key values, recursively through structured detail; sensitive
  keys are replaced with `<redacted>`.
- `install_excepthook` logs uncaught exceptions and invokes a notifier so the UI can show
  a message rather than dying silently.

### 2.6 Configuration (FR-P2 configuration surface)

- `ConfigService` stores typed durable values in `app_settings` with defaults:
  - `logging.level` (`INFO`)
  - `retention.enabled` (`false`)
  - `retention.events_days` (30)
  - `retention.alerts_days` (90)
- Typed getters/setters validate values; invalid stored values fall back to defaults
  instead of breaking startup.
- QSettings remains limited to UI-only state (window geometry and theme). Durable
  application configuration belongs in `app_settings`.
- Tests cover defaults, persistence across a container restart, typed access, and invalid
  input.

### 2.7 Retention (FR-P2-007)

The policy decision (ADR-013) remains open, so Phase 2 implements the mechanism only:

- `RetentionService.preview()` reports the configured window and how many events are older
  than the cutoff.
- `RetentionService.purge(confirm=True)` deletes only when retention is explicitly
  enabled, the window is positive, and confirmation is supplied.
- No scheduler, timer, startup purge, or implicit deletion exists. Tests prove nothing is
  removed unless the explicit opt-in path succeeds.
- Settings exposes the toggle, days, preview, and a confirmation-gated purge.

### 2.8 Composition root (bootstrap)

- `src/cerberus/bootstrap.py` resolves paths, configures logging, ensures directories,
  migrates, opens the engine, builds the store, config, services, retention service, and
  health snapshot.
- `ApplicationContext` carries services, config, health, retention, and error state;
  `ContainerProtocol` defines what the UI entry point needs.
- Startup never raises expected filesystem, migration, or validation errors to the caller.
  It logs the failure and returns a container whose `context.error` the UI renders.
- `HealthSnapshot` exposes the database path, schema version, table counts, and an error
  message; the dashboard and Settings display it.

### 2.9 UI wiring

The shell now reads the container on construction and refreshes from it when navigated
to. Existing five-state `StateView` behavior is used for empty, success, and error states.

| Page | Phase 2 behavior |
|---|---|
| Dashboard | Real alert/event/scan/quarantine/rule counts, severities, sources, recent records, DB path, schema version, and health |
| Alerts | Real rows, text/severity/status filters, pagination, selected-record inspector, linked events, empty/error states |
| Activity | Real event rows, text/severity/source filters, pagination, totals/today/critical/source metrics |
| File Scanning | Real scan history and per-scan file metadata; scan action remains disabled for Phase 3 |
| Investigations | Real cases, status filter, linked alerts, event timeline |
| Quarantine | Real records, status filter, read-only until Phase 7 |
| Reports | Real row counts and honest disabled export when no reportable data exists |
| Settings | Effective DB path, schema version, log level, storage health, retention controls |

UI modules do not import `sqlite3`, SQLAlchemy, `cerberus.data`, or `subprocess`; pages
consume only the application-facing container and services.

### 2.10 Developer seed

`python -m cerberus dev-seed` inserts a small, clearly labelled demonstration set:
one detection rule, one completed scan with two files, three events, two alerts, one
investigation with alert/event links, one quarantine record, and an audit entry.

- It never runs at normal startup.
- It refuses a non-empty database unless `--force` is supplied.
- It also accepts `CERBERUS_DEV=1` as the explicit opt-in.
- Every record is labelled `[DEMO]` and/or carries `{"demo": true}` metadata.

---

## 3. Files

**Database and migrations**

- `alembic.ini`
- `alembic/env.py`
- `alembic/script.py.mako`
- `alembic/versions/0001_initial.py`
- `src/cerberus/data/paths.py`
- `src/cerberus/data/database.py`
- `src/cerberus/data/migrations.py`
- `src/cerberus/data/schema.py`
- `src/cerberus/data/temporal.py`
- `src/cerberus/data/models.py`

**Repositories**

- `src/cerberus/data/repositories/__init__.py`
- `src/cerberus/data/repositories/base.py`
- `src/cerberus/data/repositories/scan.py`
- `src/cerberus/data/repositories/file.py`
- `src/cerberus/data/repositories/event.py`
- `src/cerberus/data/repositories/alert.py`
- `src/cerberus/data/repositories/rule.py`
- `src/cerberus/data/repositories/investigation.py`
- `src/cerberus/data/repositories/quarantine.py`
- `src/cerberus/data/repositories/audit.py`
- `src/cerberus/data/repositories/settings.py`
- `src/cerberus/data/repositories/store.py`

**Application and composition**

- `src/cerberus/application/ports.py`
- `src/cerberus/application/services.py`
- `src/cerberus/application/config.py`
- `src/cerberus/application/retention.py`
- `src/cerberus/application/container.py`
- `src/cerberus/bootstrap.py`
- `src/cerberus/logging_setup.py`
- `src/cerberus/dev_seed.py`
- `src/cerberus/__main__.py` (dispatches `dev-seed`; console script works)

**UI**

- `src/cerberus/ui/app.py`
- `src/cerberus/ui/main_window.py`
- `src/cerberus/ui/formatting.py`
- `src/cerberus/ui/pages/dashboard.py`
- `src/cerberus/ui/pages/scanning.py`
- `src/cerberus/ui/pages/alerts.py`
- `src/cerberus/ui/pages/activity.py`
- `src/cerberus/ui/pages/investigations.py`
- `src/cerberus/ui/pages/quarantine.py`
- `src/cerberus/ui/pages/reports.py`
- `src/cerberus/ui/pages/settings.py`
- Relevant component updates for repository-backed tables, filters, and states.

**Tests**

- `tests/unit/test_migrations.py`
- `tests/unit/test_repositories.py`
- `tests/unit/test_logging.py`
- `tests/unit/test_config.py`
- `tests/integration/test_bootstrap.py`
- `tests/gui/test_pages_repository.py`
- Updated `tests/gui/conftest.py` and stale assertions in `tests/gui/test_pages.py`.

**Documentation**

- `README.md`
- `docs/03-database-design.md`
- `docs/05-project-structure.md`
- `docs/08-phase-plan.md`
- `docs/PHASE-2-REPORT.md`

---

## 4. Schema and migrations

- **Reference:** `docs/schema/0001_initial.sql` remains authoritative.
- **Revision:** `0001` (`0001_initial`), no down revision; `downgrade()` drops the schema
  in reverse dependency order.
- **Tables:** the seven SRS entities plus four junction/status tables (`alert_events`,
  `alert_files`, `investigation_alerts`, `investigation_events`,
  `alert_status_history`), `audit_log`, `app_settings`, and Alembic's `alembic_version`.
- **Constraints:** every table is `STRICT`; enums are `CHECK` lists matching
  `cerberus.domain.enums`; SHA-256 and JSON validity are checked; foreign keys declare
  `CASCADE` or `SET NULL` deliberately; indexes match the reference DDL.
- **Backups:** an existing, populated database is snapshotted with `VACUUM INTO` before
  any upgrade. A database already at head is not rewritten and is not backed up.
- **Failure behavior:** Alembic errors are wrapped as `MigrationError`, logged, and
  returned to the UI; the previous database file is not partially replaced.

---

## 5. Tests and results

### Added coverage by area

| Area | Tests |
|---|---|
| Migration parity, forward/idempotent, downgrade, failure safety | `tests/unit/test_migrations.py` |
| Repository CRUD, filters, pagination, invalid records, relationships | `tests/unit/test_repositories.py` |
| Structured logging, redaction, excepthook | `tests/unit/test_logging.py` |
| Configuration defaults, validation, restart persistence, retention opt-in | `tests/unit/test_config.py` |
| Fresh start, restart persistence, corrupt DB, unknown revision, read-only path, dev seed | `tests/integration/test_bootstrap.py` |
| Repository-backed GUI success, empty, error, filters, settings | `tests/gui/test_pages_repository.py` |

### Quality gates

Commands run from the repository root:

```bash
.venv/bin/ruff check .
.venv/bin/mypy
.venv/bin/python -m pytest -q --cov
```

Results:

- `ruff check .`: **All checks passed.**
- `mypy`: **Success: no issues found in 81 source files.**
- `pytest -q --cov`: **189 passed in 226.13s.**
- Coverage: **90.94%**, exceeding the 85% gate. `tests/gui` and `__main__.py` remain
  omitted from coverage by `pyproject.toml`.

The previous 130 Phase 0/1 tests remain green; Phase 2 adds 59 net new tests. The slow
wall time is dominated by Qt GUI tests; the unit and integration portions run in a few
seconds.

The application was also launched against a real migrated database and displayed live
counts and empty states correctly.

---

## 6. Limitations and intentional exclusions

- **No operational security features.** There is no scanning, log collection, detection,
  quarantine action, report export, or update mechanism; those belong to Phases 3-8 and
  their controls remain disabled or read-only.
- **Retention policy is unset.** Only the opt-in mechanism exists. ADR-013 must still
  choose windows, data classes, count vs. age semantics, and legal/audit rules.
- **No at-rest encryption.** The database is local and mode `0600`, but not encrypted.
  This was already a documented residual risk in Phase 0.
- **Single-user local model.** No multi-user locking, remote access, or server mode.
- **Synchronous page reads.** Pages query SQLite on the UI thread. This is appropriate for
  the current data volumes and keeps Phase 2 small; large datasets in later phases may
  justify a worker or pagination tuning.
- **Demo data is not production data.** `dev-seed` is explicit, labelled, and never runs
  during startup.
- **`tests/security/` was not created.** Security-boundary tests remain a later-phase
  obligation; current tests exercise redaction, invalid records, and read-only failures.

---

## 7. Open decisions

| Decision | Needed before | Current status |
|---|---|---|
| Retention policy (ADR-013) | Phase 3 / operational data | Mechanism delivered; policy open |
| Detection engine (ADR-009) | Phase 3 | Open |
| Event sources and log formats | Phase 4 | Open |
| Rule format and correlation | Phase 5-6 | Open |
| Quarantine privilege model | Phase 7 | Open |
| Update provider | Phase 8 | Open |
| Numeric performance budgets | Incremental | Methodology defined only |

---

## 8. Acceptance criteria (FR-P2-001 to FR-P2-007)

| Requirement | Status | Evidence |
|---|---|---|
| FR-P2-001 SQLite initialization | Met | XDG path, secure permissions, pragmas, unit of work, startup creation |
| FR-P2-002 Versioned migrations | Met | Alembic `0001`, parity, forward/idempotent, downgrade, failure safety |
| FR-P2-003 Core entities | Met | All seven entities plus audit/settings and junction tables mapped and tested |
| FR-P2-004 Repository pattern | Met | Typed CRUD and entity-specific queries for every entity; invalid input rejected |
| FR-P2-005 Data relationships | Met | FKs, cascade/set-null actions, validated junctions, orphan/cascade tests |
| FR-P2-006 Logging | Met | JSON file logs, required fields, redaction, uncaught-exception handling |
| FR-P2-007 Data retention | Mechanism met; policy blocked | Opt-in preview/purge, confirmation gated, no automatic deletion, ADR-013 open |

SRS Phase 2 acceptance criteria:

- [x] Database initializes correctly.
- [x] Migrations work forward and, where safe, backward.
- [x] Repositories pass automated tests.
- [x] Data persists after application restart.
- [x] Invalid records are rejected explicitly.
- [x] Database errors return explicit results and do not crash the application.

---

## 9. Approval

Phase 2 was approved by the project owner on 2026-12-08. No Phase 3 work has begun. Phase 3
is the file scanner and malware detection engine; it requires the ADR-009 engine decision
(engine, version, signature/update path, licensing, and failure semantics) before
implementation starts.
