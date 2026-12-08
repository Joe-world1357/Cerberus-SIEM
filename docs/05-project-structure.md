# 05 - Project Structure

**Phase:** 0 deliverable (FR-P0-001 metadata; supports GDR-005, GDR-007)
**Current state:** Phase 2 delivered pending approval. The tree below reflects the
implemented data/application layers, Alembic environment, and repository-backed UI.

---

## 1. Current tree

```
Cerberus SIEM /                      # repository root (name has a trailing space)
├── Cerberus_SRS.md                  # source requirements
├── SRS_TRACEABILITY_MATRIX.md       # requirement tracing (pre-Phase 0 inspection)
├── README.md
├── pyproject.toml                   # packaging, tooling, test and coverage configuration
├── alembic.ini                      # Alembic config; URL injected at runtime
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial.py          # reference schema as a migration
├── docs/
│   ├── 00-technology-stack.md
│   ├── 01-architecture.md
│   ├── 02-component-contracts.md
│   ├── 03-database-design.md
│   ├── 04-security-boundaries.md
│   ├── 05-project-structure.md
│   ├── 06-testing-strategy.md
│   ├── 07-platform-support.md
│   ├── 08-phase-plan.md
│   ├── PHASE-0-REPORT.md
│   ├── PHASE-1-REPORT.md
│   ├── PHASE-2-REPORT.md
│   ├── PHASE-3-REPORT.md
│   └── schema/
│       └── 0001_initial.sql         # authoritative DDL (parity-tested)
├── src/
│   └── cerberus/
│       ├── __init__.py
│       ├── __main__.py              # `python -m cerberus`; dispatches dev-seed
│       ├── bootstrap.py             # composition root and startup error handling
│       ├── dev_seed.py              # explicit, labelled demo data (never at startup)
│       ├── logging_setup.py         # JSON logs, rotation, redaction, excepthook
│       ├── domain/
│       │   ├── enums.py             # stable classifications
│       │   └── entities.py          # immutable entities
│       ├── contracts/
│       │   ├── results.py           # OperationResult / OperationError
│       │   ├── types.py             # DTOs, Page/PageRequest, filters
│       │   └── protocols/           # the eight mandated interfaces
│       ├── application/
│       │   ├── ports.py             # Store + repository protocols for the app layer
│       │   ├── services.py          # CerberusService read models
│       │   ├── config.py            # typed app_settings configuration
│       │   ├── retention.py         # opt-in preview/purge (no scheduler)
│       │   ├── scanning.py          # ScanService: run + persist scan history
│       │   ├── scanner/             # LocalFileScanner, exclusions, hashing, engine seam
│       │   └── container.py         # ApplicationContext, HealthSnapshot
│       ├── data/
│       │   ├── paths.py             # XDG resolution and 0700/0600 permissions
│       │   ├── database.py          # engine, pragmas, Database.session unit of work
│       │   ├── migrations.py        # Alembic runner, VACUUM INTO backup, checks
│       │   ├── schema.py            # embedded reference DDL + statement splitter
│       │   ├── temporal.py          # UTC <-> canonical ISO-8601 helpers
│       │   ├── models.py            # SQLAlchemy mapping for every table
│       │   └── repositories/
│       │       ├── base.py          # typed generic CRUD/pagination
│       │       ├── scan.py, file.py, event.py, alert.py
│       │       ├── rule.py, investigation.py, quarantine.py
│       │       ├── audit.py, settings.py
│       │       └── store.py         # SqliteStore aggregate
│       ├── integrations/
│       │   ├── __init__.py          # placeholder (Phase 4/7/8)
│       │   └── clamav/              # approved Phase 3 engine adapter (ADR-009)
│       └── ui/                      # Phase 1 shell, repository-backed in Phase 2
│           ├── app.py               # Qt bootstrap, entry point, single instance
│           ├── main_window.py       # navigation shell and window persistence
│           ├── persistence.py       # QSettings keys and theme persistence
│           ├── single_instance.py   # QLocalServer guard
│           ├── formatting.py        # shared display formatting
│           ├── components/          # reusable widgets and page states
│           ├── pages/               # the nine required page layouts
│           └── theme/               # tokens, generated QSS, vector icons
└── tests/
    ├── conftest.py
    ├── unit/                        # schema, repository, migration, logging, config, scanner
    ├── integration/                 # bootstrap, restart persistence, startup failures
    └── gui/                         # Phase 1 shell + repository/scan-backed page tests
```

---

## 2. Planned additions by phase

| Path | Phase | Purpose |
|---|---|---|
| `src/cerberus/ui/main_window.py` | 1 | Shell and navigation (delivered) |
| `src/cerberus/ui/pages/` | 1 | Dashboard, Scanner, Alerts, Activity, Log Analysis, Investigations, Quarantine, Reports, Settings (delivered; repository-backed in 2) |
| `src/cerberus/ui/components/` | 1 | Reusable table, filters, badges, dialogs, notifications, states (delivered) |
| `src/cerberus/ui/theme/` | 1 | QSS tokens, spacing, typography, severity colors (delivered) |
| `src/cerberus/bootstrap.py` | 2 | Composition root (delivered) |
| `src/cerberus/data/database.py` | 2 | Connection factory, PRAGMAs, unit of work (delivered) |
| `src/cerberus/data/models.py` | 2 | SQLAlchemy models matching `0001_initial.sql` (delivered) |
| `src/cerberus/data/repositories/` | 2 | One repository per entity (delivered) |
| `src/cerberus/application/` | 2 | Ports, read-model service, config, opt-in retention (delivered) |
| `alembic/` | 2 | Alembic environment and `0001_initial` (delivered) |
| `src/cerberus/application/scanner/` | 3 | `LocalFileScanner`, hashing, traversal, exclusions (delivered) |
| `src/cerberus/integrations/clamav/` | 3 | Approved ClamAV engine adapter (delivered) |
| `src/cerberus/application/scanning.py` | 3 | `ScanService` orchestration and history persistence (delivered) |
| `src/cerberus/application/logs/` | 4 | Pipeline manager, `BaseLogParser`, format parsers |
| `src/cerberus/integrations/linux/` | 4 | journald/syslog collector, filesystem primitives |
| `src/cerberus/application/detection/` | 5 | Rule loader, `ThreatDetectionEngine`, dedup |
| `src/cerberus/application/alerts/` | 5-6 | `AlertIncidentController`, investigation service |
| `src/cerberus/application/quarantine/` | 7 | `QuarantineManager` orchestration |
| `src/cerberus/integrations/privileged/` | 7 | Helper client / protocol (mechanism TBD) |
| `src/cerberus/application/reporting/` | 8 | `ReportingService`, CSV/JSON writers |
| `src/cerberus/integrations/updates/` | 8 | Signature verification and installer |
| `tests/security/` | 2+ | Boundary and malicious-input tests (planned; not yet created) |
| `tests/e2e/` | 3+ | Controlled end-to-end workflows |
| `tests/fixtures/` | 1+ | Small synthetic, non-malicious fixtures with a README |
| `resources/` | 8 | Packaged non-code assets; Phase 1 draws icons and QSS in code |
| `packaging/` | 8 | PyInstaller spec, AppImage/deb metadata |
| `scripts/` | 2+ | Development utilities (backup, fixture generation) |

---

## 3. Module rules

1. **One public concern per module.** A file named `scanner.py` does not also own
   persistence or UI.
2. **Contract-first.** New cross-layer behavior is added to `cerberus.contracts` first,
   then implemented.
3. **No catch-all utilities package.** Shared code belongs in `domain` or `contracts`;
   avoid a `utils.py` dumping ground.
4. **No UI imports in tests of business logic.** Business tests use fakes and temporary
   XDG directories.
5. **Test filenames mirror the module** (`test_event_collector.py`, not `test_stuff.py`).
6. **Migrations are not edited after release.** Add a new migration instead.
7. **Fixture data is labeled.** Any sample log or file lives under `tests/fixtures/` with a
   README stating it is synthetic and non-operational.
8. **No secrets or machine-specific paths** in source or docs.

---

## 4. Naming

| Kind | Convention | Example |
|---|---|---|
| Packages | lowercase, singular domain concept | `application/quarantine` |
| Modules | `snake_case` | `threat_detection_engine.py` |
| Protocols | `I` prefix | `IDetectionEngine` |
| Entities | singular noun | `SecurityAlert` |
| Repository implementations | `Sqlite` prefix | `SqliteAlertRepository` |
| Tests | `test_<module>.py` | `test_threat_detection_engine.py` |
| Error codes | `snake_case` | `destination_conflict` |

---

## 5. Repository hygiene

The directory is not a git repository. Phase 1 did not initialize one, so the Phase 0 and
Phase 1 baselines are recorded only in files and reports; initializing version control
remains an owner decision. The folder name has a trailing space; the owner chose to keep
the current folder as the project root, so commands and tooling must quote the path.
Renaming is optional and would require updating any external shortcuts.
