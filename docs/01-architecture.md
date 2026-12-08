# 01 - Architecture

**Phase:** 0 (FR-P0-001 to FR-P0-005, ARCH-01 to ARCH-09)
**Status:** Proposed architecture, accepted subject to Phase 0 sign-off.
**Related:** `00-technology-stack.md`, `02-component-contracts.md`, `03-database-design.md`,
`04-security-boundaries.md`.

---

## 1. Architectural style

Cerberus is a **layered modular desktop application**. It runs as a local process, stores
all data in SQLite, and has no mandatory network dependency. The design deliberately
separates four layers plus a shared domain/contracts kernel:

```mermaid
flowchart TB
    subgraph L1["Layer 1 - Presentation (cerberus.ui)"]
        UI["Qt Widgets, view models, dialogs"]
    end
    subgraph L2["Layer 2 - Business logic (cerberus.application)"]
        SVC["Scanner service, pipeline, detection,\nalert/investigation, quarantine, reporting"]
    end
    subgraph K["Shared kernel"]
        DOM["cerberus.domain\nentities + enums"]
        CON["cerberus.contracts\nprotocols + DTOs + results"]
    end
    subgraph L3["Layer 3 - Data access (cerberus.data)"]
        REPO["Repositories, SQLite connections,\nmigrations, settings, retention"]
    end
    subgraph L4["Layer 4 - External integration (cerberus.integrations)"]
        ADP["Linux collectors, filesystem,\napproved detection engine, reputation, updates"]
    end

    UI --> SVC
    SVC --> CON
    REPO -. implements .-> CON
    ADP -. implements .-> CON
    SVC --> DOM
    CON --> DOM
    REPO --> DOM
    ADP --> DOM
```

Dotted arrows are runtime implementations injected by the composition root; they are not
compile-time imports from business logic.

---

## 2. Layer responsibilities

### Layer 1 - Presentation (`cerberus.ui`)

**Owns:** Dashboard, File Scanning, Alerts, Activity, Log Analysis, Investigations,
Quarantine, Reports, Settings; reusable widgets; view models; navigation; UI state
machine.

**Must not:** import `cerberus.data` or `cerberus.integrations`, open SQLite, spawn
processes, implement detection rules, or fabricate results. Screens render
`OperationResult` values and explicit empty/error states.

**Threading:** widgets live on the Qt GUI thread. Long operations run through application
services on `QThreadPool` workers; results return by Qt signal. No widget is touched from
a worker.

### Layer 2 - Business logic (`cerberus.application`)

**Owns:**

| Service | Phase | Responsibility |
|---|---|---|
| `MalwareScannerEngine` | 3 | Implements `IFileScanner`: traversal, exclusions, metadata, streaming SHA-256, verdicts, cancellation. |
| `LogPipelineManager` | 4 | Orchestrates collection, normalization, parsing, deduplication, and persistence. |
| `LinuxLogParser` / `BaseLogParser` | 4 | Format-specific, validated parsing with per-record errors. |
| `ThreatDetectionEngine` | 5 | Implements `IDetectionEngine`; loads, validates, and evaluates rules. |
| `AlertIncidentController` | 5-6 | Converts findings into alerts; status transitions; deduplication. |
| `InvestigationService` | 6 | Investigations, event linking, timelines, correlation basis. |
| `QuarantineManager` | 7 | Eligibility, confirmation, integrity checks, isolation/restoration orchestration. |
| `ReportingService` | 8 | Implements `IReportGenerator`; CSV/JSON export from repositories. |

**Must not:** import `cerberus.ui`, `cerberus.data`, `cerberus.integrations`, `sqlite3`,
`sqlalchemy`, or `subprocess`. Dependencies arrive through constructor injection as
contract types.

### Layer 3 - Data access (`cerberus.data`)

**Owns:** connection factory, SQLAlchemy models, Alembic migrations, repository
implementations, settings store, retention jobs.

**Rules:** one repository per persistent entity; transactions owned here; no business
rules; no Qt imports; no UI imports. Repositories implement `IAlertRepository` (Phase 6)
and the additional repository protocols added in Phase 2.

**SQLite settings:** `PRAGMA foreign_keys=ON`, WAL journal, `synchronous=NORMAL`,
`busy_timeout=5000`, one connection per thread, writes serialized. See
`03-database-design.md`.

### Layer 4 - External integration (`cerberus.integrations`)

**Owns:** Linux event collection (`systemd` journal and/or syslog files, approved in
Phase 4), filesystem primitives, the approved file-detection engine adapter, optional
reputation provider, update verification, and the client for the Phase 7 privileged
helper.

**Rules:** platform-specific code is isolated in subpackages (for example
`integrations/linux/`, `integrations/windows/`). `subprocess` is allowed here only; all
calls use argument lists, absolute binaries, timeouts, and sanitized environments. A
Windows adapter can be added without touching Layers 1-2.

### Shared kernel

`cerberus.domain` contains immutable entities and stable enums. `cerberus.contracts`
contains protocol definitions, DTOs, and `OperationResult`. Both are dependency-free
except for the standard library and each other in one direction:
`contracts -> domain`.

---

## 3. Dependency rules and enforcement

| From \ To | ui | application | data | integrations | contracts | domain |
|---|---|---|---|---|---|---|
| ui | - | allowed | **forbidden** | **forbidden** | allowed | allowed |
| application | **forbidden** | - | **forbidden** | **forbidden** | allowed | allowed |
| data | **forbidden** | **forbidden** | - | **forbidden** | allowed | allowed |
| integrations | **forbidden** | **forbidden** | **forbidden** | - | allowed | allowed |
| contracts | **forbidden** | **forbidden** | **forbidden** | **forbidden** | - | allowed |
| domain | **forbidden** | **forbidden** | **forbidden** | **forbidden** | **forbidden** | - |

`tests/unit/test_architecture.py` parses every source file with `ast` and fails the build
on a forbidden edge. It also enforces that only `integrations` imports `subprocess` and
only `data` imports SQLite/SQLAlchemy.

**Composition root:** `cerberus.bootstrap` (added in Phase 2) is the only module allowed
to import concrete repositories and adapters. It constructs services with protocol-typed
dependencies and hands view models to `ui`. This keeps the dependency arrows pointing
toward abstractions while still allowing concrete wiring in one place.

---

## 4. Runtime model

### Process model

- **Phases 1-6:** one GUI process.
- **Phase 7+:** the GUI process stays unprivileged. Operations that need elevation are
  sent to a narrow helper process through an approved platform mechanism. The helper
  accepts a fixed verb set and structured arguments, never a shell string. The mechanism
  itself is an open decision (ADR-015) and is not implemented in Phase 0.
- **Optional online reputation/updates:** outbound only, user-enabled, never required for
  core operation.

### Threading

| Work | Execution |
|---|---|
| Widget rendering and navigation | Qt GUI thread |
| Folder scan / hashing | `QThreadPool` worker owned by the scanner service |
| Log import and parsing | Worker; bounded batches |
| Event collection | Worker / timer, bounded batches |
| Rule evaluation | Worker or batched background job |
| SQLite reads/writes | Called from services; one connection per thread; writes serialized |

Every long-running contract accepts a `CancellationToken` and reports progress through a
callback. Cancellation is cooperative. A cancelled scan is stored as `cancelled`, never
as `clean`.

### Error model

- Expected failures return `OperationResult.failure(code, message, detail, retryable)`.
- Unexpected programmer errors raise; they are caught at the UI boundary and shown as an
  error state with a correlation ID, never as a successful result.
- `OperationCancelled` is reserved for cooperative cancellation.
- A scan error must map to `FileVerdict.SCAN_ERROR`, never `CLEAN` (FR-P3-006).
- Every UI data screen implements: initial, loading, empty, success, error.

### Logging

- Stdlib `logging`, JSON-lines, rotating file in the XDG state directory.
- Required fields: `timestamp`, `level`, `component`, `operation`, `message`; optional
  `error_code`, `error_detail`, `correlation_id`.
- Redaction filter: no credentials, no raw file contents, no full log payloads at INFO,
  no quarantine storage paths beyond the record ID.
- Audit-worthy events (alert status changes, quarantine operations) also go to the
  `audit_log` table, not only to the application log.

---

## 5. Data flows

### 5.1 Manual file scan

```mermaid
sequenceDiagram
    actor U as User
    participant UI as File Scanner screen
    participant S as MalwareScannerEngine
    participant E as Detection engine adapter
    participant DB as ScanRepository / FileMetadataRepository
    U->>UI: choose file or folder
    UI->>S: scan(ScanTarget, ScanOptions, progress, token)
    S->>S: validate target, apply exclusions
    loop each discovered file
        S->>S: read metadata, stream SHA-256
        S->>E: detect(path, hash, metadata)
        E-->>S: verdict, name, source, or error
        S->>S: classify (never error => clean)
        S-->>UI: ProgressUpdate
    end
    S->>DB: persist ScanResult and FileMetadata
    S-->>UI: OperationResult[ScanReport]
    UI-->>U: real summary, findings, errors, history
```

### 5.2 Host event monitoring

```
OS source -> Linux event collector (Layer 4) -> normalization -> LogPipelineManager
          -> persistence -> ThreatDetectionEngine -> AlertIncidentController
          -> SQLite -> Alerts / Activity UI
```

A collection failure is stored and surfaced as `COLLECTION_ERROR`; it is never converted
into a detection or an empty "all clear" batch.

### 5.3 Imported log

```
User selects file -> format allowlist -> ILogParser -> normalized events
                  -> persistence -> detection -> processing summary
```

The summary reports total, parsed, rejected, skipped, findings, and errors.

### 5.4 Alert and investigation

```
Detection finding -> AlertIncidentController -> SecurityAlert
                  -> evidence + related events/files -> investigation
                  -> chronological timeline -> status transition + audit
```

### 5.5 Quarantine

```
Eligible finding -> explicit confirmation -> re-verify identity/hash
                 -> application-controlled quarantine store -> QuarantineRecord
                 -> operation result (success or explicit failure)
```

Restoration is the reverse operation with a second confirmation and destination-conflict
handling.

---

## 6. Component dependency diagram

```mermaid
flowchart LR
    UI["Presentation\n(Dashboard, Scanner, Alerts, ...)"]
    SVC["Application services"]
    CON["Contracts\nIFileScanner, IEventCollector, ILogParser,\nIDetectionEngine, IAlertRepository,\nIQuarantineManager, IReportGenerator,\nIReputationProvider"]
    DB["Data\nrepositories + migrations"]
    INT["Integrations\nLinux collector, engine adapter,\nfilesystem, helper client"]
    SQL[("SQLite")]

    UI --> SVC
    SVC --> CON
    CON -.-> DB
    CON -.-> INT
    DB --> SQL
    INT --> SQL
```

`MalwareScannerEngine`, `ThreatDetectionEngine`, `AlertIncidentController`,
`InvestigationService`, `QuarantineManager`, and `ReportingService` are concrete
application services that implement or consume the contracts. They can be unit-tested
with fakes and without Qt or SQLite.

---

## 7. Design decisions that protect the requirements

| Risk | Architectural control |
|---|---|
| UI reaches into the database | Import guard test; services expose use cases only. |
| Platform code leaks everywhere | All OS calls behind `IEventCollector` / integration subpackages. |
| Fake monitoring or alerts | Contracts return explicit empty/error results; UI has no sample-data path. |
| Scan error shown as clean | Separate `FileVerdict.SCAN_ERROR`; contract test enforces an error message. |
| Detection logic coupled to UI | `IDetectionEngine` has no Qt imports; architecture test enforces. |
| Privileged command injection | Helper boundary with fixed verbs, no shell; Phase 7 security tests. |
| Duplicate alerts | Deduplication belongs to `AlertIncidentController` / engine, originals retained. |
| Silent data loss | Repository failures are `OperationResult` errors; migrations and backups in Phase 2. |

---

## 8. Deferred architecture work

These are intentionally not designed in Phase 0:

- Windows adapters (deferred by ADR-008; contracts stay neutral).
- Malware engine selection and signature update mechanism (ADR-009, Phase 3).
- Rule language and correlation predicates (ADR-010, Phase 5).
- Retention policy (ADR-013, Phase 2).
- Privileged helper transport and authorization (ADR-015, Phase 7).
- Update signing and distribution (ADR-014, Phase 8).
- At-rest database encryption. The initial release relies on OS file permissions; this
  is a documented residual risk in `04-security-boundaries.md`.
