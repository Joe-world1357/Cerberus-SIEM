# Cerberus

Local-first desktop security operations application for Linux (Windows deferred by
approved scope decision - see `docs/00-technology-stack.md`, ADR-008).

This repository is being built incrementally from `Cerberus_SRS.md`. **Only approved
phases are implemented.** Phase 0 (requirements and architecture), Phase 1 (desktop
foundation and UI shell), and Phase 2 (SQLite and core application services) are
approved. Phase 3 (file scanner and malware detection) is delivered pending owner
sign-off. Scanning uses the installed ClamAV engine; detection rules, log collection,
alert workflows, quarantine actions, reporting, and updates remain out of scope, and the
application never presents fabricated security data. Records only appear from the
database, from real scans, or from the explicitly labelled `dev-seed` command.

## Status

| Phase | Scope | Status |
|---|---|---|
| 0 | Requirements and architecture finalization | Approved |
| 1 | Desktop foundation and UI shell | Approved |
| 2 | SQLite and core application services | Approved |
| 3 | File scanner and malware detection | Delivered, pending approval |
| 4 | Event collection and log ingestion | Not started |
| 5 | Threat detection engine | Not started |
| 6 | Alert management and investigation | Not started |
| 7 | Quarantine and restoration | Not started |
| 8 | Reporting, settings, release | Not started |

## Phase 0 artifacts

- `docs/00-technology-stack.md` - approved stack and decision records.
- `docs/01-architecture.md` - layers, dependency rules, runtime model, data flows.
- `docs/02-component-contracts.md` - interface catalog and error semantics.
- `docs/03-database-design.md` - ERD, schema conventions, migration strategy.
- `docs/schema/0001_initial.sql` - reference initial schema (executed by Phase 2).
- `docs/04-security-boundaries.md` - trust boundaries and privilege model.
- `docs/05-project-structure.md` - folder layout and ownership.
- `docs/06-testing-strategy.md` - test levels, tooling, gates.
- `docs/07-platform-support.md` - Linux baseline and deferred Windows plan.
- `docs/08-phase-plan.md` - complete phase breakdown and approval gates.
- `docs/PHASE-0-REPORT.md` - required completion report (SRS Section 17).
- `src/cerberus/domain/` - entity dataclasses and stable enumerations.
- `src/cerberus/contracts/` - the eight mandated interfaces and their DTOs.
- `tests/unit/` - contracts, entities, architecture rules, and schema validation.

## Phase 1 artifacts

- `src/cerberus/__main__.py`, `src/cerberus/ui/app.py` - entry point, Qt bootstrap,
  single-instance guard.
- `src/cerberus/ui/main_window.py` - navigation shell and window-state persistence.
- `src/cerberus/ui/pages/` - all nine required page layouts with honest unavailable
  states.
- `src/cerberus/ui/components/` - tables, filters, badges, dialogs, notifications,
  drop zone, and the five-state `StateView`.
- `src/cerberus/ui/theme/` - dark/light design tokens, generated QSS, and vector icons.
- `tests/gui/` - navigation, page, component, state, theme, persistence, and
  single-instance tests.
- `docs/PHASE-1-REPORT.md` - required completion report.

## Phase 2 artifacts

- `alembic.ini`, `alembic/` - Alembic environment and `0001_initial` revision.
- `src/cerberus/data/` - XDG paths, SQLite engine and pragmas, unit of work, migration
  runner with pre-upgrade backups, SQLAlchemy models, and typed repositories.
- `src/cerberus/application/` - ports, `CerberusService` read models, `ConfigService`,
  opt-in `RetentionService`, and the application container.
- `src/cerberus/bootstrap.py` - composition root; startup failure is returned as a
  visible application error instead of an exception.
- `src/cerberus/logging_setup.py` - structured JSON logging with rotation and redaction.
- `src/cerberus/dev_seed.py` - explicit `python -m cerberus dev-seed` demonstration data.
- `src/cerberus/ui/pages/` - pages now read real repository data and handle empty/error
  states; scanning and quarantine actions stay read-only until their phases.
- `tests/unit/test_migrations.py`, `test_repositories.py`, `test_logging.py`,
  `test_config.py`, `tests/integration/test_bootstrap.py`,
  `tests/gui/test_pages_repository.py` - Phase 2 verification.
- `docs/PHASE-2-REPORT.md` - required completion report.

## Phase 3 artifacts

- `src/cerberus/application/scanner/` - `LocalFileScanner` (recursive traversal,
  streaming SHA-256, exclusions, progress, cancellation, verdict classification),
  validated exclusion patterns, and the `EngineClient` seam.
- `src/cerberus/integrations/clamav/` - the approved ClamAV CLI adapter (ADR-009).
- `src/cerberus/application/scanning.py` - `ScanService`: runs a scan and persists the
  scan row and per-file metadata; recovers interrupted scans at startup.
- `src/cerberus/ui/pages/scanning.py` - target selection, exclusions, worker-thread
  scan with live progress and cancellation, scan history, and per-scan file details.
- `tests/unit/test_hashing.py`, `test_exclusions.py`, `test_scanner.py`,
  `test_clamav.py`, `test_scanning_service.py`,
  `tests/gui/test_scanning_page.py` - Phase 3 verification.
- `docs/PHASE-3-REPORT.md` - required completion report.

## Development

Requires Python 3.12+ and a Linux host.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -U pip
python -m pip install -e ".[dev,gui,db]"

ruff check .
mypy
pytest
```

Run the desktop application (Linux, Qt 6.8+):

```bash
python -m cerberus
```

The first launch creates the database, applies Alembic migrations to head, and opens the
shell. No demo data is inserted automatically.

### Database, logs, and migrations

- Database: `$XDG_DATA_HOME/cerberus/cerberus.db`, falling back to
  `~/.local/share/cerberus/cerberus.db`. Directories are created owner-only (0700) and
  the database file is tightened to 0600.
- Logs: `$XDG_STATE_HOME/cerberus/logs/cerberus.log` (rotating JSON lines; redacted).
- Backups: before upgrading an existing database, a timestamped `VACUUM INTO` snapshot is
  written to `$XDG_DATA_HOME/cerberus/backups/`.
- Migrations run automatically at startup. They can also be invoked directly from the
  repository root, for example:
  `CERBERUS_DB_PATH=/tmp/cerberus-dev.db .venv/bin/alembic upgrade head`.
- `CERBERUS_DB_PATH` overrides the database location for development and tests.

### Developer demo data

The pages read the real database and stay empty until records exist. To exercise the
wired Phase 2/3 UI, insert clearly labelled `[DEMO]` records explicitly:

```bash
python -m cerberus dev-seed --force
```

`dev-seed` never runs at startup. It refuses to modify a non-empty database unless
`--force` is given (or `CERBERUS_DEV=1` is set), and every seeded row carries demo
metadata. Remove the database file (or point `CERBERUS_DB_PATH` at a temporary file) to
start clean.

### File scanning

Phase 3 scans real files with the installed ClamAV engine. Install it from your
distribution (for example `sudo apt install clamav`) and refresh signatures with
`sudo freshclam` (or the packaged `clamav-freshclam` service). The adapter uses
`clamdscan` when a daemon is available, otherwise `clamscan`.

- Open **File Scanning**, choose a file or folder, optionally set exclusions, and press
  **Start scan**.
- Progress, threats, and errors update live; **Cancel scan** stops after the current file.
- Results are persisted: scan history and per-file SHA-256/verdict details are shown
  below.
- If ClamAV is missing, the page explains why scanning is disabled instead of failing.
- Exclusions are stored in `app_settings` and listed on the page.

### Retention

Retention is opt-in and never scheduled (ADR-013 is still open). The Settings page exposes
the toggle, window, preview, and an explicit purge confirmation; nothing is deleted unless
retention is enabled and the purge is confirmed.

## Scope note

The SRS requires Windows and Linux. The project owner approved **Linux-only for the
current milestone**. All platform-specific behavior stays behind contracts
(`IEventCollector`, `IFileScanner`, privileged helper), so a Windows adapter can be
added later without changing the UI or business logic. This is a scope deviation, not
an architecture change; it is recorded in ADR-008 and must be revisited before release.
