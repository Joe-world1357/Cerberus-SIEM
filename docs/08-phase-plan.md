# 08 - Phase Plan

**Source:** `Cerberus_SRS.md` Sections 5-13 and 17-18.
**Purpose:** Divide the SRS into independently verifiable phases and define the approval
gate for each. Only one approved phase is implemented at a time (GDR-001).

---

## 1. Phase map

```mermaid
flowchart LR
    P0["Phase 0\nArchitecture"] --> P1["Phase 1\nDesktop UI shell"]
    P1 --> P2["Phase 2\nSQLite + services"]
    P2 --> P3["Phase 3\nFile scanner + detection"]
    P2 --> P4["Phase 4\nEvent collection + logs"]
    P3 --> P5["Phase 5\nThreat detection"]
    P4 --> P5
    P5 --> P6["Phase 6\nAlerts + investigation"]
    P6 --> P7["Phase 7\nQuarantine + restore"]
    P6 --> P8["Phase 8\nReporting + release"]
    P7 --> P8
```

Phases 3 and 4 both depend on Phase 2 and may be developed in either order, but Phase 5
needs Phase 4's normalized events to be meaningful. The UI shell (Phase 1) may display
honest "unavailable" states until later services exist.

| Phase | Objective | Primary FRs | Status |
|---|---|---|---|
| 0 | Requirements and architecture finalization | FR-P0-001..005 | **Approved** |
| 1 | Desktop foundation and UI shell | FR-P1-001..007 | **Approved** |
| 2 | SQLite and core application services | FR-P2-001..007 | **Approved** |
| 3 | File scanner and malware detection | FR-P3-001..010 | **Delivered, pending approval** |
| 4 | Event collection and log ingestion | FR-P4-001..010 | Not started |
| 5 | Threat detection engine | FR-P5-001..009 | Not started |
| 6 | Alert management and investigation | FR-P6-001..010 | Not started |
| 7 | Quarantine and restoration | FR-P7-001..008 | Not started |
| 8 | Reporting, settings, final integration | FR-P8-001..008 | Not started |

---

## 2. Phase 0 - Requirements and architecture finalization

**Objective:** establish the technical foundation before implementation.

**Delivered**

- Technology decision record (`00-technology-stack.md`).
- Four-layer architecture, dependency rules, runtime model (`01-architecture.md`).
- Eight component contracts and result semantics (`02-component-contracts.md`,
  `src/cerberus/contracts/`).
- Entity vocabulary (`src/cerberus/domain/`).
- Initial schema and migration strategy (`03-database-design.md`,
  `docs/schema/0001_initial.sql`).
- Security boundaries and elevated-operation model (`04-security-boundaries.md`).
- Project structure (`05-project-structure.md`).
- Testing strategy and executed Phase 0 tests (`06-testing-strategy.md`).
- Platform baseline and Windows deferral plan (`07-platform-support.md`).

**Exit criteria**

- [x] All required technologies selected (Python, PySide6, SQLite, SQLAlchemy/Alembic,
      stdlib logging, pytest, PyInstaller/AppImage).
- [x] Architecture responsibilities documented.
- [x] Platform-specific boundaries defined (Linux baseline; Windows deferred by approved
      deviation).
- [x] All eight major interfaces documented and executable.
- [x] No unresolved architectural dependency prevents Phase 1.
- [x] Contracts, schema, and dependency rules pass automated tests.

**Open items carried forward:** malware engine (Phase 3), Linux event sources and log
formats (Phase 4), rule format and correlation criteria (Phase 5-6), retention (Phase 2),
quarantine privilege model (Phase 7), update provider (Phase 8), numeric performance
targets (incremental).

---

## 3. Phase 1 - Desktop foundation and user interface

**Objective:** a real, launchable desktop shell with the complete navigation structure.

**Scope**

- Application entry point, Qt application bootstrap, single-instance guard.
- Main window with nine sections: Dashboard, File Scanning, Alerts, Activity, Log
  Analysis, Investigations, Quarantine, Reports, Settings.
- Dashboard sections: monitoring status, recent findings, active scans, component health,
  recent activity, system information. Until services exist, each section shows an honest
  `unavailable`/`not implemented` state - never simulated data.
- Reusable components: navigation items, data tables, search, filters, status/severity
  indicators, dialogs, confirmation dialogs, notifications, loading/empty/error states.
- Design system: spacing, typography, colors, severity palette, responsive layout.
- Every data-driven screen implements initial, loading, empty, success, and error states.
- Window geometry/state persistence; keyboard navigation; accessible labels.

**Out of scope:** real scans, database access, event collection, detection, quarantine,
reports. Those screens are layouts with honest unavailable states.

**Deliverables:** running app, navigation, all page layouts, shared component library,
UI tests, updated install instructions.

**Exit criteria**

- Application launches on Ubuntu 22.04/24.04.
- All nine navigation items work; no broken paths; no restart required.
- All page layouts exist and use the shared components.
- No screen presents fake security results or fabricated monitoring status.
- UI tests cover navigation and the five states.

**Dependency:** Phase 0 approval; `pip install -e ".[dev,gui]"`.

---

## 4. Phase 2 - Database and core application services

**Objective:** local persistence and shared application services.

**Scope**

- SQLite initialization at the XDG data path with secure permissions.
- Alembic migration `0001` implementing `docs/schema/0001_initial.sql`; parity test.
- SQLAlchemy models and repositories for all seven entities plus audit/settings.
- Explicit relationship validation (events-alerts, scans-files, alerts-investigations,
  alerts-quarantine, investigations-events).
- Structured logging with component/operation/error fields and redaction.
- Configuration store; backup before migration; startup schema-version check.
- Retention: mechanism implemented (preview, opt-in purge, confirmation); policy remains
  open (ADR-013) and no automatic deletion runs.
- Composition root (`bootstrap.py`) wiring repositories and services.

**Delivered:** all scope above; see `docs/PHASE-2-REPORT.md`. The dashboard, alerts,
activity, scanning history, investigations, quarantine, reports, and settings pages read
the database; `python -m cerberus dev-seed` provides labelled demo rows; startup failures
render as an explicit error state rather than a crash.

**Out of scope:** UI wiring beyond replacing unavailable states with repository-backed
reads; scanning; detection.

**Exit criteria**

- [x] Database initializes; migrations work forward and (where safe) backward.
- [x] Repositories pass unit and integration tests, including invalid-record rejection.
- [x] Data persists across restart.
- [x] Relationships enforced by foreign keys and tested.
- [x] Database errors return explicit results and do not crash the app.
- [x] Migration failure leaves a usable previous state and a clear error.

---

## 5. Phase 3 - File scanner and malware detection

**Objective:** real manual file and folder scanning with an approved engine.

**Prerequisite decision (ADR-009):** resolved - ClamAV via the local `clamdscan` /
`clamscan` executable (see ADR-009). Signature databases are managed by the operating
system.

**Scope**

- File/folder selection and recursive traversal with exclusions and permission handling.
- Metadata: name, path, size, extension, mtime, SHA-256 (streaming).
- Scanner implementing `IFileScanner`; ClamAV adapter behind the contract.
- Verdicts: known malicious, suspicious, clean, inconclusive, scan error, skipped.
- Progress: discovered, processed, current target, fraction, threats, errors.
- Safe cancellation; scan history persisted; hash re-verification.
- Scan UI states and result details.

**Delivered:** see `docs/PHASE-3-REPORT.md`. `LocalFileScanner` handles traversal,
hashing, exclusions, progress, and cancellation; `ClamAvClient` is the approved engine;
`ScanService` persists history; the scanning page runs scans on a worker thread with
progress, cancellation, exclusions, and per-scan file details.

**Exit criteria**

- [x] Real files scan; hashes match `sha256sum`.
- [x] Every result originates from the approved engine; no simulated detections.
- [x] A permission/engine failure is `scan_error`, never `clean`.
- [x] Cancellation leaves consistent history.
- [x] Exclusions are visible and validated.
- [x] Tests cover all verdicts and error paths.

---

## 6. Phase 4 - Event collection and log ingestion

**Objective:** supported Linux event collection and imported-log analysis.

**Prerequisite decisions:** Linux sources (journald and/or syslog), approved formats,
field mappings, permission requirements, and rotation/cursor behaviour.

**Scope**

- `LinuxEventCollector` implementing `IEventCollector`, isolated under
  `integrations/linux/`.
- Source provenance: platform, source name, collection time, original time, status.
- `LogPipelineManager` and `BaseLogParser`; only approved formats.
- Import UI, format validation, per-record errors, raw preservation where permitted.
- Processing summary: total, parsed, rejected, skipped, findings, errors.
- Event persistence and retrieval; monitoring health surface.
- Explicit failures for missing permissions/unsupported sources.

**Exit criteria**

- Supported sources collect real events; unsupported sources fail visibly.
- Malformed records do not crash the application or abort the whole file.
- Summaries are accurate; events persist and are retrievable.
- Collection health shows last success, errors, and missing permissions.
- No empty success is used to mask a collection failure.

---

## 7. Phase 5 - Threat detection engine

**Objective:** rule-based analysis of collected and imported events.

**Prerequisite decisions (ADR-010):** rule format, operators, thresholds/windows,
confidence semantics, and correlation criteria (with Phase 6).

**Scope**

- `ThreatDetectionEngine` implementing `IDetectionEngine`, UI-independent.
- Rule loading, validation, versioning, enable/disable, storage.
- Deterministic evaluation with matched IDs, evidence, explanation, severity, time.
- Provenance: known-malicious match, heuristic, suspicious, collection error,
  inconclusive - never conflated.
- Deduplication that preserves original events.
- Rule test mechanism against sample events.
- Findings passed to `AlertIncidentController`.

**Exit criteria**

- Rules load and validate; invalid rules are rejected with reasons.
- Positive and negative cases are tested; results reproducible.
- Evidence and explanations attach to every finding.
- Detection works headless, without Qt.
- Duplicate suppression is defined and tested.

---

## 8. Phase 6 - Alert management and investigation

**Objective:** a complete review and investigation workflow.

**Scope**

- Alert listing and filters (time, severity, source, type, status, category), search.
- Alert detail: description, rule, evidence, events, files, provenance, recommended steps.
- Status workflow with recorded transitions.
- Investigation creation from an alert; event/alert association; chronological timeline.
- Correlation only with a documented, defensible basis.
- Audit history for alert/investigation changes.

**Exit criteria**

- Alerts and evidence come from SQLite.
- Filters/search return correct results.
- Investigation relationships persist.
- Timelines use real event timestamps.
- Unsupported correlations are not fabricated.
- Status transitions and audit history are complete.

---

## 9. Phase 7 - Quarantine and restoration

**Objective:** safe, user-confirmed response operations.

**Prerequisite decision (ADR-015):** privilege mechanism, helper packaging, authorization,
and audit transport.

**Scope**

- Eligibility rules and explicit confirmation naming the target/action.
- Secure quarantine store, collision-resistant names, integrity verification before and
  after, overwrite prevention, restoration metadata.
- Restore with confirmation, hash verification, conflict handling.
- Privileged operations isolated in the helper; no UI-level commands.
- Operation history for successes and failures.
- Quarantine listing and status.

**Exit criteria**

- Eligible files quarantine; identity/integrity verified.
- Restoration works; destination conflicts handled safely.
- Failed/partial operations never report success.
- Unauthorized access to quarantine content is prevented.
- Injection/TOCTOU/confirmation-bypass tests pass.

---

## 10. Phase 8 - Reporting, settings, and final integration

**Objective:** complete the application and prepare release builds.

**Prerequisite decisions (ADR-014):** update provider, signing keys, distribution channel,
and performance budgets.

**Scope**

- CSV/JSON reports from persisted data; optional PDF only after validation.
- Export filtering/selection; safe destination handling.
- Settings: monitoring, exclusions, rules, retention, privacy, optional online
  integrations, updates; persisted across restart.
- Component health: database, scanner, collectors, parsers, detection engine, updates.
- Authenticated update verification and safe installation.
- PyInstaller/AppImage (and optional deb) packaging.
- Full workflow test and release documentation.

**Exit criteria**

- Reports contain only real persisted data; exports are valid.
- Settings persist; health statuses are accurate.
- Update authenticity is verified; untrusted updates are rejected.
- Supported Linux packages install and launch.
- No critical integration tests fail.
- Known limitations (including Windows deferral and no at-rest encryption) are documented.

---

## 11. Cross-cutting workstreams

| Workstream | Starts | Notes |
|---|---|---|
| Logging/observability | Phase 2 | Structured logs + health surfaces; audit from Phase 6 |
| Security testing | Phase 2 | Boundary tests grow with each phase |
| Documentation | Every phase | Install/usage/limitations updated (GDR-007) |
| Performance measurement | Phase 1 | Baseline startup; numeric budgets approved incrementally |
| Packaging | Phase 1 (dev), Phase 8 (release) | Early AppImage smoke avoids late surprises |
| Windows support | Deferred | Revisit before release or when owner re-approves scope |

---

## 12. Approval and change control

1. The agent implements one phase only.
2. At the end of a phase, the agent submits the completion report required by SRS
   Section 17 and waits for approval.
3. A phase is complete only when every mandatory acceptance criterion and previous-phase
   regression test passes (GDR-010).
4. Changes to the stack, layer rules, schema, or a contract require an ADR update and
   owner approval before code.
5. Open decisions from SRS Section 18 are resolved at their gate; they are never invented
   silently.

### Phase gate checklist

- [ ] Scope implemented; nothing from a later phase slipped in.
- [ ] No fake data or mock behavior in production paths.
- [ ] Automated tests added and passing; previous phases still green.
- [ ] Security tests for the new boundary pass.
- [ ] Docs and install instructions updated.
- [ ] Completion report produced.
- [ ] Owner approval recorded before the next phase starts.

---

## 13. SRS Section 18 decisions - status

| Decision | Required before | Status |
|---|---|---|
| Programming language and desktop framework | Phase 0 | **Resolved:** Python 3.12+ / PySide6 |
| Exact Windows/Linux versions | Phase 0 | **Resolved:** Ubuntu 22.04/24.04; Windows deferred (ADR-008) |
| Malware detection engine | Phase 3 | **Resolved:** ClamAV CLI adapter (ADR-009) |
| Windows event sources | Phase 4 | Blocked by Windows deferral |
| Linux event sources | Phase 4 | Open |
| Imported-log formats | Phase 4 | Open |
| Detection-rule format | Phase 5 | Open (ADR-010) |
| Correlation criteria | Phase 5-6 | Open |
| Quarantine privilege model | Phase 7 | Open (ADR-015) |
| Update provider | Phase 8 | Open (ADR-014) |
| Retention policy | Phase 2 | Mechanism implemented (opt-in); policy Open (ADR-013) |
| Performance targets | Phase 0-8 | Methodology defined; numeric budgets pending |
