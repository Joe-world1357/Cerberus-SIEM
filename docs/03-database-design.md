# 03 - Database Design and Migration Strategy

**Phase:** 0 design (FR-P0-004); **implemented in Phase 2** (FR-P2-001 to FR-P2-007)
**Reference DDL:** `docs/schema/0001_initial.sql`
**Validation:** `tests/unit/test_schema.py` executes the DDL in SQLite and asserts its
constraints, foreign keys, cascades, and uniqueness rules. Phase 2 adds
`tests/unit/test_migrations.py`, which applies migration `0001` to a temporary database
and compares the resulting schema with the reference DDL.

Phase 2 implements the schema with SQLAlchemy 2.0 models and the Alembic revision
`alembic/versions/0001_initial.py`. `src/cerberus/data/schema.py` embeds the reference DDL
verbatim (minus the Alembic-owned version table); a test fails if the embedded copy and
`docs/schema/0001_initial.sql` diverge.

---

## 0. Implemented layout

| Concern | Implementation |
|---|---|
| Path resolution | `src/cerberus/data/paths.py` (`AppPaths.from_environment`) |
| Engine, pragmas, unit of work | `src/cerberus/data/database.py` (`Database`, `create_database_engine`) |
| Migration runner, backup, startup checks | `src/cerberus/data/migrations.py` |
| Embedded reference DDL | `src/cerberus/data/schema.py` |
| ORM mapping | `src/cerberus/data/models.py` |
| Repositories | `src/cerberus/data/repositories/` (one module per entity plus `store.py`) |
| Application ports and services | `src/cerberus/application/ports.py`, `services.py`, `config.py`, `retention.py` |
| Composition root | `src/cerberus/bootstrap.py` |

The database path is `$XDG_DATA_HOME/cerberus/cerberus.db`
(`~/.local/share/cerberus/cerberus.db` fallback), overridable with `CERBERUS_DB_PATH`.
Directories are created with mode 0700 and the database file is set to 0600 after
migration. Backups are written to `$XDG_DATA_HOME/cerberus/backups/`.

---

## 1. Principles

1. **One local SQLite database** at `$XDG_DATA_HOME/cerberus/cerberus.db`.
2. **Foreign keys are always enforced.** SQLite defaults them off per connection.
3. **Integrity is structural where possible.** Enumerations, counters, hashes, and
   relationships are constrained in the schema as well as in the domain.
4. **Original evidence is retained.** Alerts link to original events/files; deduplication
   never deletes the underlying records.
5. **No invented data.** Optional columns are `NULL`, not filled with placeholders.
6. **Forward-only in production.** Destructive migrations require explicit approval.

---

## 2. Entity-relationship diagram

```mermaid
erDiagram
    SCAN_RESULTS ||--o{ FILE_METADATA : "produces"
    SCAN_RESULTS |o--o{ SECURITY_ALERTS : "related_scan_id"
    LOG_EVENTS }o--o{ SECURITY_ALERTS : "alert_events"
    FILE_METADATA }o--o{ SECURITY_ALERTS : "alert_files"
    SECURITY_ALERTS ||--o{ QUARANTINE_RECORDS : "related_alert_id"
    SECURITY_ALERTS ||--o{ ALERT_STATUS_HISTORY : "transitions"
    INVESTIGATIONS }o--o{ SECURITY_ALERTS : "investigation_alerts"
    INVESTIGATIONS }o--o{ LOG_EVENTS : "investigation_events"
    DETECTION_RULES ||--o{ SECURITY_ALERTS : "rule evidence (logical)"
    AUDIT_LOG }o--|| SECURITY_ALERTS : "polymorphic reference"
```

The physical schema uses explicit junction tables (`alert_events`, `alert_files`,
`investigation_alerts`, `investigation_events`) so that link metadata and timestamps can
be stored and foreign keys enforced.

### Relationship rules

| Relationship | Cardinality | Delete behaviour | Required by |
|---|---|---|---|
| `scan_results` -> `file_metadata` | 1:N | `CASCADE` (removing a scan removes its file rows) | FR-P2-005 |
| `scan_results` -> `security_alerts.related_scan_id` | 1:N | `SET NULL` (alert survives scan cleanup) | FR-P2-005 |
| `log_events` <-> `security_alerts` | N:M via `alert_events` | both `CASCADE` | FR-P2-005 |
| `file_metadata` <-> `security_alerts` | N:M via `alert_files` | both `CASCADE` | FR-P6-004 |
| `security_alerts` -> `quarantine_records.related_alert_id` | 1:N | `SET NULL` (history survives) | FR-P2-005, FR-P7-008 |
| `investigations` <-> `security_alerts` | N:M via `investigation_alerts` | both `CASCADE` | FR-P2-005, FR-P6-007 |
| `investigations` <-> `log_events` | N:M via `investigation_events` | both `CASCADE` | FR-P2-005, FR-P6-008 |
| `security_alerts` -> `alert_status_history` | 1:N | `CASCADE` | FR-P6-005, FR-P6-010 |
| `audit_log` -> any entity | logical | no FK (intentional) | FR-P6-010 |

---

## 3. Conventions

| Concern | Convention |
|---|---|
| Primary keys | Canonical UUIDv4 strings (`TEXT`) |
| Foreign keys | Same UUID type, `REFERENCES ...`, explicit delete action |
| Timestamps | ISO-8601 UTC text, e.g. `2026-12-07T09:30:00.000Z` |
| JSON | `TEXT` containing a JSON object, `CHECK (json_valid(column))` |
| Booleans | `INTEGER` with `CHECK (value IN (0,1))` |
| Tables | `STRICT` (SQLite 3.38+) |
| Naming | `snake_case`, plural tables, `idx_<table>_<column>` indexes |
| Enumerations | `TEXT` with `CHECK` matching `cerberus.domain.enums` exactly |

Storing enums as text keeps exports readable and avoids ordinal drift. The value sets are
asserted in tests.

### Timestamp handling

- Domain objects carry timezone-aware `datetime` values.
- The repository converts to UTC and writes the canonical string; reads return
  timezone-aware UTC values.
- Imported events keep their original timestamp when known, normalised to UTC, with the
  original offset/record preserved in `raw_data`/`metadata` when permitted.

### JSON field shapes (Phase 0 reserved)

| Column | Shape |
|---|---|
| `log_events.metadata` | object; reserved keys `source_platform`, `source_name`, `collected_at`, `collection_status` |
| `security_alerts.evidence` | object; matching rule, matched fields, event excerpts, hashes |
| `detection_rules.definition` | object; opaque until the Phase 5 rule format is approved |
| `audit_log.detail` | object; before/after values or operation parameters |
| `app_settings.value` | any JSON value; keyed setting |

JSON schemas are validated in the owning service before persistence. The database only
enforces that the value is valid JSON.

---

## 4. Table summary

| Table | Purpose | Key constraints |
|---|---|---|
| `scan_results` | One manual scan | status enum, non-negative counters, `completed_at >= started_at` |
| `file_metadata` | Per-file metadata and verdict | SHA-256 hex, verdict enum, unique `(scan_id, file_path)` |
| `log_events` | Normalized host/imported events | severity enum, JSON metadata |
| `security_alerts` | Findings for review | status/severity enums, JSON evidence, `updated_at >= created_at` |
| `alert_events` | Alert-to-event evidence | composite PK, both FKs cascade |
| `alert_files` | Alert-to-file evidence | composite PK, both FKs cascade |
| `detection_rules` | Validated rules | unique name, JSON definition, version >= 1, enabled 0/1 |
| `investigations` | Analyst case | status enum, timestamps ordered |
| `investigation_alerts` | Case-to-alert links | composite PK |
| `investigation_events` | Case-to-event links | composite PK |
| `quarantine_records` | Response history | SHA-256 hex, unique stored path, status enum |
| `alert_status_history` | Status transitions | status enums, actor required |
| `audit_log` | Cross-entity audit trail | JSON detail |
| `app_settings` | Persisted configuration | JSON value |
| `alembic_version` | Migration version | managed by Alembic |

Counters (`files_scanned`, `threats_detected`, `errors_count`) are non-negative. A scan
that ends in `SCAN_ERROR` contributes to `errors_count` and never to a clean verdict.

---

## 5. Indexes

Indexes support the query patterns the UI will actually use:

- Events: timestamp, source, `(category, event_type)`, severity.
- Alerts: status, severity, created time, detection source, related scan.
- Files: scan, SHA-256 (reputation/dedup lookups), verdict.
- Quarantine: SHA-256, status, related alert.
- Junctions: reverse lookup by event/file/alert.
- Status history: `(alert_id, changed_at)` for timelines.
- Audit: `(entity_type, entity_id, recorded_at)`.

No index is added speculatively for columns that are not filtered or joined.

---

## 6. Connection and transaction policy

Phase 2 configures every connection with the pragmas below
(`PRAGMA_STATEMENTS` in `src/cerberus/data/database.py`):

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA busy_timeout = 5000;
PRAGMA temp_store = MEMORY;
```

Additional rules:

- One session per unit of work; the engine permits Qt threads to use pooled connections
  sequentially, but a `Session` is never shared between threads.
- Writes go through a serialized unit of work. SQLite permits one writer at a time;
  `busy_timeout` handles brief contention but long transactions are avoided.
- Repository methods own transaction boundaries; callers do not commit.
- A failed transaction is rolled back and returned as `db_error`; partial writes must not
  survive.
- The database file is created with mode `0600`; its directory is `0700`.
- `VACUUM` is not run during normal operation; `VACUUM INTO` is used for consistent
  backups.

Implemented as `Database.session()`: it yields a SQLAlchemy `Session`, commits on success,
rolls back on any exception, and always closes. `create_database_engine` uses
`check_same_thread=False` so a Qt worker is not rejected, while the session factory keeps
one unit of work per call. Repositories catch `IntegrityError`/`SQLAlchemyError` and map
them to `OperationResult.failure` with stable error codes instead of raising into the UI.

---

## 7. Repository mapping

| Repository | Entity | Status |
|---|---|---|
| `SqliteScanRepository` | `ScanResult` | Implemented in Phase 2; populated in Phase 3 |
| `SqliteFileMetadataRepository` | `FileMetadata` | Implemented in Phase 2; populated in Phase 3 |
| `SqliteEventRepository` | `LogEvent` | Implemented in Phase 2; populated in Phase 4 |
| `SqliteAlertRepository` | `SecurityAlert` | Implemented in Phase 2; workflow completed in Phase 6 |
| `SqliteDetectionRuleRepository` | `DetectionRule` | Implemented in Phase 2; used in Phase 5 |
| `SqliteInvestigationRepository` | `Investigation` | Implemented in Phase 2; workflow completed in Phase 6 |
| `SqliteQuarantineRepository` | `QuarantineRecord` | Implemented in Phase 2; actions added in Phase 7 |
| `SqliteAuditRepository` | `AuditEntry` | Implemented in Phase 2 |
| `SqliteSettingsRepository` | configuration | Implemented in Phase 2 |

All repositories share `SqliteRepository`: typed `add`, `get`, `list`, `update`, `delete`,
and `count`, pagination through `PageRequest`/`Page`, and consistent `OperationResult`
errors. Entity-specific modules add the required filters: alerts by
severity/status/time/source, events by source/severity/category/time/text, scans by
status/target, files by scan/SHA-256, rules by enabled/type, investigations by status, and
quarantine by status/alert. Junction link operations validate both endpoints and reject
dangling references before the foreign key fires.

`SqliteStore` groups the repositories and exposes the flat surface consumed by
`cerberus.application.ports.Store`. The application layer depends only on those protocols;
`cerberus.application` never imports `cerberus.data`.

---

## 8. Migration strategy

**Tool:** Alembic.
**Location:** `alembic/` with `alembic/versions/0001_initial.py`.
**Version table:** `alembic_version`.

Rules:

1. One reviewed migration (or a coherent migration group) per phase.
2. Migration IDs are monotonic and descriptive, e.g.
   `0001_initial`, `0002_retention_settings`.
3. Migrations are tested twice: against an empty database and against the previous
   released schema.
4. Before applying a migration, create a consistent backup with `VACUUM INTO`.
5. SQLite has limited `ALTER TABLE`; use Alembic batch mode for column changes.
6. Downgrades are provided when safe. Destructive downgrades are documented and require
   approval; data loss is never silent.
7. No migration may leave the application able to start with an incompatible schema.
8. The reference DDL and the current migration head must pass a parity test.
9. Migration failures roll back and surface a clear startup error; the application must
   not continue with a partially migrated database.

Phase 2 implements the startup flow in `cerberus.data.migrations.upgrade_database`:

| Situation | Result |
|---|---|
| Database missing | Create it, run `upgrade head`, report `created` |
| Known older revision | Back up, run `upgrade head`, report `migrated` |
| Already at head | No write, no backup, report `ready` |
| Revision unknown to this build | Refuse with a clear "update Cerberus" error |
| Tables but no `alembic_version` | Refuse rather than guess at the schema |
| Migration raises | Prior database remains usable; startup reports `error` |

The application then reads `alembic_version` and table counts for the dashboard health
surface. Every migration failure is caught in `bootstrap.build_container`, logged, and
returned as an `ApplicationContext.error` that the UI renders with `StateView`.

---

## 9. Retention (mechanism implemented, policy OPEN)

FR-P2-007 remains blocked on the retention decision (ADR-013), so Phase 2 implements the
mechanism without choosing a policy:

- `app_settings` stores `retention.enabled` (default `false`), `retention.events_days`
  (default 30), and `retention.alerts_days` (default 90).
- `RetentionService.preview()` reports how many events are older than the configured
  window; it never deletes.
- `RetentionService.purge(confirm=True)` deletes only when retention is explicitly
  enabled, the window is valid, and the caller confirms. The UI requires a confirmation
  dialog.
- No scheduler, timer, or startup purge exists. A test proves nothing is deleted unless
  the explicit call succeeds.

Still to decide when ADR-013 is approved: data classes and default windows, age versus
count policy, audit/legal interaction, deletion order, and preview/confirm wording.

---

## 10. Backup, recovery, and sensitivity

- **Backup:** `VACUUM INTO '<destination>'` produces a consistent snapshot while the
  database is open. Manual export is a Phase 8 feature; pre-migration backup is Phase 2.
- **Recovery:** restore the snapshot before starting the application. WAL/SHM files must
  not be mixed with a snapshot.
- **Sensitivity:** the database contains file paths, hashes, event messages, alert
  evidence, and investigation notes. It is local-only and `0600`.
- **Encryption at rest:** not implemented in the initial release. This is a documented
  residual risk. If added later, it must use an OS keyring-protected key and a migration
  path, not an embedded password.
- **Logs:** never duplicate full raw event payloads or quarantine contents.
