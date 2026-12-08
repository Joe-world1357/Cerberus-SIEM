# 00 - Technology Stack and Decision Records

**Phase:** 0 (FR-P0-001, FR-P0-002)
**Status:** Accepted for Phase 1 on 2026-12-07 by the project owner.
**Scope note:** Linux is the only supported platform for this milestone. Windows work is
deferred (ADR-008), not removed from the product requirements.

This document is the technology decision record required by FR-P0-001. Decisions that
the SRS reserves for later phases are left open and listed at the end; they are not
silently assumed anywhere in the code.

---

## 1. Selected stack at a glance

| Concern | Selection | Minimum version | Status |
|---|---|---|---|
| Language | Python | 3.12 (dev and build) | Accepted |
| Desktop framework | PySide6 / Qt 6 Widgets | 6.8 | Accepted |
| UI styling | Qt Style Sheets (QSS) design tokens | - | Accepted |
| Persistence | SQLite | 3.38 | Accepted |
| DB access / migrations | SQLAlchemy 2.0 + Alembic | 2.0 / 1.13 | Accepted (used in Phase 2) |
| Logging | Python `logging` + JSON formatter + rotating file handler | stdlib | Accepted |
| Testing | pytest, pytest-qt, pytest-cov, Hypothesis | current | Accepted |
| Static analysis | ruff, mypy (strict) | current | Accepted |
| Packaging | PyInstaller onedir + AppImage; optional `.deb` | current | Accepted (built in Phase 8) |
| Configuration | TOML (`tomllib`) + `platformdirs` | stdlib / current | Accepted |
| Supported OS | Ubuntu 22.04 / 24.04 LTS, x86_64 | - | Accepted |
| Optional secrets | OS keyring via `keyring` | current | Deferred to Phase 8 |

The runtime interpreter is bundled by PyInstaller. End users do not need Python
installed; Python 3.12+ is a developer and build requirement only.

---

## 2. Decision records

### ADR-001 - Python 3.12+ as the implementation language

**Decision:** Implement Cerberus in Python 3.12 or newer.

**Rationale**

- The product's hard problems are parsing, filesystem integrity, process isolation, and
  testable business rules, not raw UI rendering. Python has mature libraries for all of
  them and keeps the security logic readable and auditable.
- Stdlib coverage (`hashlib`, `sqlite3`, `logging`, `tomllib`, `subprocess`) reduces the
  dependency and supply-chain surface.
- The graduation-project context favours a language the owner and reviewers can inspect.
- Python 3.12 provides PEP 695 generics and modern typing used by the contracts.

**Consequences**

- Distribution requires a bundled interpreter (PyInstaller) rather than relying on the
  host Python.
- CPU-bound hashing and scanning must move off the UI thread (see architecture).
- Windows event-log access will later use `pywin32` behind an adapter; it is not a
  Phase 1 dependency.

**Rejected alternatives:** Rust/Tauri (strong security posture, but a new toolchain and
slower iteration for this team), C#/.NET (viable, but weaker fit for the existing
prototype's parsing experience and Linux-first lab), Electron (adds a browser runtime
and Node supply chain without benefiting a local Qt-style tool).

### ADR-002 - PySide6 with Qt Widgets

**Decision:** Build the desktop UI with PySide6 (Qt 6) using Qt Widgets and QSS, not QML
and not an embedded web view.

**Rationale**

- Native desktop behaviour, accessible widgets, and predictable Linux packaging.
- Qt Widgets suits dense technical screens (tables, filters, split views) required by
  Phases 1 and 6.
- PySide6 is the official Qt for Python binding (LGPLv3), with a stable 6.x line and
  Python 3.13 support.
- QML would add a second language and animation/state model without a product need.

**Consequences**

- The UI layer is still strictly presentation-only; widgets call application services.
- Qt objects live on the GUI thread. Long operations use `QThreadPool` workers and
  signals; services never touch widgets.
- LGPL obligations apply (dynamic linking, license notices). This must be reviewed
  before any distribution.

**Rejected alternatives:** PyQt6 (GPL/commercial licensing is stricter for a
proprietary app), Tkinter (insufficient table/filter ergonomics), web UI (violates the
no-web-client constraint and the prototype conflict C-06).

### ADR-003 - SQLite accessed through SQLAlchemy 2.0, migrated with Alembic

**Decision:** Use SQLite as the only datastore, SQLAlchemy 2.0 for typed models and
queries, and Alembic for versioned migrations, all behind repositories.

**Rationale**

- FR-P2-002 requires versioned migrations; Alembic provides a reviewed, reversible
  migration history instead of ad-hoc `CREATE TABLE` calls.
- SQLAlchemy's declarative models express the relationships in FR-P2-005 explicitly and
  reduce hand-written SQL injection risk.
- The repository pattern keeps SQLAlchemy out of the business and UI layers, satisfying
  ARCH-06.

**Consequences**

- Phase 0 publishes a reference DDL; Phase 2 must implement it as a migration and add a
  parity test against the reference.
- SQLite connections are per-thread; writes are serialized. WAL mode, `foreign_keys=ON`,
  and a busy timeout are mandatory connection settings.
- SQLAlchemy is not imported outside `cerberus.data` (enforced by
  `tests/unit/test_architecture.py`).

**Rejected alternatives:** raw `sqlite3` only (viable and dependency-free, but requires
a hand-written migration runner and manual relationship validation), MongoDB/Postgres/
Elasticsearch (violates local-first SQLite and the prototype conflict C-05).

### ADR-004 - Structured logging with the standard library

**Decision:** Use `logging` with a JSON-lines formatter and a rotating file handler.
Fields: `timestamp`, `level`, `component`, `operation`, `message`, `error_code`,
`error_detail`, `correlation_id`. No third-party logging framework.

**Rationale:** FR-P2-006 requires timestamp, level, component, operation, and error
details. Stdlib logging is auditable, dependency-free, and easy to test. JSON keeps logs
machine-readable for later diagnosis without a log server.

**Consequences:** A redaction filter is mandatory and tested. File contents, raw log
payloads, credentials, and quarantine paths beyond the record ID are never logged at
INFO.

### ADR-005 - pytest-based test toolchain

**Decision:** pytest + pytest-qt + pytest-cov + Hypothesis, with ruff and strict mypy.

**Rationale:** GDR-006 requires automated tests for every business-logic module. Qt
integration tests need `pytest-qt`; property-based tests are valuable for parsers and
path validation. Ruff and mypy enforce the module boundaries and typing discipline early.

**Consequences:** `QT_QPA_PLATFORM=offscreen` is used on headless CI. Coverage gates
start at 85% for Phase 0 code and will be raised per phase for business logic.

### ADR-006 - PyInstaller and AppImage packaging

**Decision:** Produce a PyInstaller `onedir` build, wrapped as an AppImage for portable
Linux distribution; add a `.deb` package if the release review requires it.

**Rationale:** AppImage avoids distro-specific dependency resolution while bundling Qt
plugins; `onedir` is easier to diagnose than `onefile` and starts faster. Signing and
update verification are Phase 8 concerns (ADR-014).

**Consequences:** The build must bundle the Qt platform plugins (`xcb`, `wayland`) and
the SQLite library actually used by Python. Packaging tests run on the supported Ubuntu
baseline.

### ADR-007 - XDG directories and TOML configuration

**Decision:** Use `platformdirs` and the XDG base-directory specification:

| Purpose | Location |
|---|---|
| Configuration | `$XDG_CONFIG_HOME/cerberus/config.toml` (default `~/.config/cerberus/`) |
| Database and quarantine | `$XDG_DATA_HOME/cerberus/` (default `~/.local/share/cerberus/`) |
| Logs | `$XDG_STATE_HOME/cerberus/logs/` (default `~/.local/state/cerberus/logs/`) |
| Cache | `$XDG_CACHE_HOME/cerberus/` (default `~/.cache/cerberus/`) |

**Rationale:** Predictable, backed-up user data; no writes into the installation
directory; testable by overriding `XDG_*` environment variables.

**Consequences:** Application data directory is `0700`; the database and quarantine
files are `0600`. Tests use temporary XDG roots and never touch the real profile.

### ADR-008 - Linux-first scope (approved deviation)

**Decision:** Implement and support Linux only for this milestone. Keep Windows
contracts and boundaries intact but do not claim Windows support.

**Why this is a deviation:** The SRS product definition requires Windows and Linux
(Section 2.1, FR-P0-002, GDR-008). The project owner explicitly approved Linux-only for
the current milestone on 2026-12-07.

**Mitigations**

- `IEventCollector` and the privileged-helper boundary are platform-neutral.
- No Linux-only path, permission, or event API may leak into `application`, `domain`,
  or `contracts`.
- `docs/07-platform-support.md` records the Windows adapter plan and the capabilities
  that remain unimplemented.
- The deviation must be re-approved before final release; it does not satisfy the SRS's
  Windows acceptance criterion.

**Revisit trigger:** start of Phase 4 (event collection) or earlier if the graduation
review requires both platforms.

### ADR-009 - Malware detection engine (RESOLVED: ClamAV)

**Status:** Resolved for Phase 3 (owner-approved 2026-12-08). Adapter:
`src/cerberus/integrations/clamav/`.

**Decision:** Use **ClamAV** through its local command-line scanner
(`clamdscan` when a `clamd` daemon is present, otherwise `clamscan`). The engine is
reached only through `IFileScanner`; the application layer depends on the small
`EngineClient` protocol and never imports the adapter.

**Licensing:** ClamAV is distributed under the GNU GPL v2. Cerberus invokes it as a
separate installed executable; it does not link ClamAV libraries into the application.

**Signature/update path:** Signature databases and updates are owned by the operating
system (`/var/lib/clamav`, refreshed by `freshclam` or the distribution's ClamAV
service). Cerberus does not download signatures in Phase 3; the Phase 8 update provider
covers application updates, not the AV database.

**Failure semantics:**

| Engine outcome | Cerberus verdict |
|---|---|
| Exit `0` | `clean` |
| Exit `1` with `path: Signature FOUND` | `known_malicious` with the signature name |
| Exit `1` without a signature name | `inconclusive` (never clean) |
| Exit `2` or any other code | `scan_error` with engine output |
| Timeout / process cannot start | `scan_error` |
| Binary missing | engine health `unavailable`; every file is `scan_error` |

The command runs with an argument list and no shell. Engine output is untrusted text and
is never interpreted as a path or command.

### ADR-010 - Detection rule format (OPEN)

**Status:** Open until Phase 5. The `DetectionRule.definition` field is an opaque JSON
object. Phase 0 does not define matching semantics, operators, or a YAML/JSON schema.
The Phase 5 gate must approve a validated format with rule versioning, evidence, and
explanations.

### ADR-011 - Identifiers and timestamps

**Decision:** Canonical UUIDv4 strings for IDs; timezone-aware UTC `datetime` in the
domain; ISO-8601 UTC text in SQLite (`2026-12-07T09:30:00.000Z`).

**Rationale:** Stable across backups and merges, no auto-increment leakage, unambiguous
ordering and display. Localization happens at the UI edge only.

### ADR-012 - Severity scale

**Decision:** `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`, ordered as listed.

**Rationale:** The SRS requires severity indicators and filtering but does not fix a
scale. Five levels are sufficient for file verdicts and event rules and map cleanly to
UI badges and report ordering.

### ADR-013 - Retention policy (OPEN)

**Status:** Open until Phase 2. No retention values are hard-coded. The schema reserves
no policy table because inventing one now would pre-empt the decision. Phase 2 must
approve data classes, default retention windows, deletion behaviour, and user
configuration before implementing FR-P2-007.

### ADR-014 - Update provider (OPEN)

**Status:** Open until Phase 8. No update endpoint, key, or distribution channel is
chosen. Phase 8 must approve an authenticated update mechanism and signing keys.

### ADR-015 - Quarantine privilege model (OPEN)

**Status:** Open until Phase 7. Phase 0 documents the security boundary
(`docs/04-security-boundaries.md`) but does not choose between `pkexec`/Polkit and a
setuid helper. The decision must be made before any privileged code is written.

---

## 3. Explicitly not adopted

The preserved Sentinel-AI prototype is **not** the Cerberus stack. These are excluded:

- FastAPI/HTTP service, Streamlit, browser dashboards (no web client; C-01, C-06).
- Elasticsearch, Splunk, Docker Compose (local-first SQLite; C-05).
- Gemini/LLM enrichment and Isolation Forest alerts (not in the requirement set; C-04).
- Automatic IP blocking or user revocation (non-goal; C-03).

---

## 4. Environment verified on 2026-12-07

| Check | Result |
|---|---|
| Host | Linux |
| Python | 3.13.11 |
| SQLite | 3.46.1 |
| PySide6 available | 6.11.2 installed; 6.12.1 on PyPI |
| `venv` | available |
| Node/Tauri toolchain | not required (rejected stack) |

Phase 0 does not import Qt at runtime; the PySide6 dependency is installed and smoke-
tested in Phase 1. The stack choice is recorded here so Phase 1 cannot drift.
