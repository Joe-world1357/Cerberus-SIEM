# Cerberus SRS Traceability Matrix

**Source of requirements:** `Cerberus_SRS.md` (Implementation Edition, Document Version 1.0, based on Cerberus SRS v0.10, Draft).
**Inspection date:** 2026-12-06.
**Scope of this document:** Requirements traceability and repository comparison only. Phase 0 has not been implemented.
**Status of technology decisions:** None of the Section 18 decisions are approved in this repository. No Cerberus architecture document exists yet.

Derived identifiers (PC, NG, ARCH, COMP, WF, TEST, AC, FA) are traceability labels for unnumbered SRS statements. They are not original SRS IDs. Original IDs (GDR, FR-Pn, NFR) are copied from the SRS.

## Status vocabulary

| Status | Meaning |
|---|---|
| Not started | No Cerberus implementation exists. |
| Reference only | Analogous code exists in the preserved Sentinel-AI prototype. It does not satisfy the Cerberus requirement. |
| Conflict | Prototype behavior contradicts the requirement and must not be treated as Cerberus behavior. |
| Open decision | SRS Section 18 requires an explicit decision before the dependent phase. None of these decisions are approved. |

## Repository inspection

The workspace `/home/jmr0xd/Documents/Gradution` is not a git repository. It contains two trees:

| Path | Contents |
|---|---|
| `Cerberus SIEM /Cerberus_SRS.md` | Full phased implementation SRS (1,217 lines). This is the only Cerberus document. The directory name has a trailing space. |
| `github old rebo/SIEM-Cyber-main/` | Preserved prior project, documented as Sentinel-AI / AI-Powered SIEM. Python FastAPI service, Streamlit dashboard, Elasticsearch, Splunk, Docker Compose. |

No Cerberus application source, tests, schema, interface specifications, or Phase 0 architecture pack exist.

### Prototype inventory (preserved, not Cerberus)

| File | What it actually does |
|---|---|
| `main.py` | Uvicorn entry point and console logging. |
| `api.py` | FastAPI: API-key auth, log-source configuration, alert query, log search, health. |
| `siem_engine.py` | Pipeline: LLM analysis, Isolation Forest, rules, Elasticsearch, Splunk HEC, automated mitigation. |
| `log_collector.py` | Async file tail. JSON, a Common Log Format heuristic, or raw message passthrough. |
| `rule_engine.py` | In-memory sliding-window rules: brute force, privilege escalation, credential stuffing. Rules are Python callables, not a validated rule file. |
| `anomaly_detection.py` | scikit-learn Isolation Forest. |
| `llm_analysis.py` | Gemini or Ollama enrichment. |
| `storage.py` | Elasticsearch index `siem_logs`. |
| `dashboard.py` | Streamlit UI reading Elasticsearch. |
| `sentinel_ai/splunk_integration.py` | Splunk HEC forwarder. |
| `sentinel_ai/mitigation.py` | Mock automatic IP block and user-access revocation. |
| `config.py` | Required environment variables, including cloud and cluster credentials. |
| `tests/test_rule_engine.py`, `tests/test_siem_engine.py` | Pytest coverage for the rule engine and engine lifecycle. |
| `ARCHITECTURE.md` | Elasticsearch, Streamlit, LLM, anomaly detection, Splunk. |
| `docker-compose.yml`, `Dockerfile` | Elasticsearch, Splunk, and the API on a Docker network. |

---

## Conflict register

These conflicts are documented for approval. No architecture change has been made.

### C-01 — Product shape

- **SRS:** Local-first desktop application for Windows and Linux. SQLite. No mandatory cloud backend. No web client. Not an enterprise SIEM replacement (Sections 2, 2.1, 2.2).
- **Prototype:** Network service with Streamlit, Elasticsearch, Splunk, and Docker.
- **Proposed resolution:** Keep the prototype unchanged as prior work. Build Cerberus as a separate application that follows the SRS. Do not delete or rewrite the prototype, and do not extend it as if it were Cerberus.

### C-02 — Architecture document

- **SRS:** Four layers (presentation, business logic, data access, external integration), dependency rules, and the component list in Section 3. Technology is selected in Phase 0.
- **Prototype `ARCHITECTURE.md`:** Log collector, LLM, anomaly detector, rule engine, Elasticsearch, Streamlit, API.
- **Proposed resolution:** Treat `ARCHITECTURE.md` as historical documentation of Sentinel-AI. Phase 0 must write a new Cerberus architecture document. Do not silently adopt Elasticsearch, Streamlit, Splunk, or a web API as the Cerberus stack.

### C-03 — Automatic remediation

- **SRS:** Non-goal “Unvalidated automatic remediation” (Section 2.2). Phase 7 requires explicit user confirmation before quarantine or restoration.
- **Prototype:** `AutomatedMitigator` automatically blocks IPs and revokes users. The implementation is explicitly mock.
- **Proposed resolution:** Do not port automatic mitigation into Cerberus. Quarantine stays user-confirmed and Phase 7-scoped. Leaving the mock in the prototype avoids presenting it as Cerberus functionality (GDR-002).

### C-04 — Detection mechanisms not in the SRS

- **SRS detection:** Approved malware engine through `IFileScanner` (Phase 3, engine not yet chosen) and rule-based `ThreatDetectionEngine` (Phase 5). Optional online reputation only when the user enables it (NFR-004).
- **Prototype:** LLM analysis and Isolation Forest run on every log batch and can drive alerts and mitigation.
- **Proposed resolution:** Do not add LLM or ML anomaly detection to the Cerberus requirement set. Reuse only if a later, explicit requirements change approves them. Until then they remain prototype-only.

### C-05 — Persistence

- **SRS:** SQLite, versioned migrations, repository pattern (Phase 2).
- **Prototype:** Elasticsearch bulk indexing. No SQLite schema.
- **Proposed resolution:** Cerberus persistence is SQLite as specified. Elasticsearch remains prototype storage.

### C-06 — Presentation and privilege boundary

- **SRS:** Desktop screens call application services. No database access and no privileged operations from the UI (Section 3.1, FR-P7-007).
- **Prototype:** Streamlit reads Elasticsearch directly (`dashboard.py`). FastAPI is the service boundary, which is a different architecture.
- **Proposed resolution:** Do not treat the Streamlit dashboard or the HTTP API as the Cerberus presentation layer.

### C-07 — Open decisions versus existing code

- **SRS Section 18:** Do not invent programming language, desktop framework, OS versions, malware engine, event sources, log formats, rule format, correlation criteria, quarantine privilege model, update provider, retention policy, or performance targets.
- **Prototype implies:** Python, FastAPI, Streamlit, Elasticsearch, pytest, Docker. Those choices answer a different product.
- **Proposed resolution:** Phase 0 may recommend a stack and record rationale. It must not treat the prototype stack as already approved, and it must not start Phase 1 until the Phase 0 acceptance criteria are approved.

### C-08 — Folder name

- The Cerberus directory is named `Cerberus SIEM ` with a trailing space.
- **Proposed resolution:** Rename when the Phase 0 folder structure is approved. Not renamed in this inspection.

---

## What may inform later phases

These are ideas in the prototype. They are not an implementation of the named requirement, and they are not approved for porting until the owning phase starts.

| Prototype element | Later Cerberus use, only after that phase is approved |
|---|---|
| Sliding-window rule evaluation and the three built-in rule ideas | Phase 5, after the detection-rule format is approved. Must become validated rule definitions with evidence, explanation, provenance, and deduplication as specified. |
| `tests/test_rule_engine.py` positive and window-expiry cases | Pattern for Phase 5 tests. |
| File tail plus JSON / heuristic line parsing | Input to Phase 4 only after imported-log formats and Linux sources are approved. |
| API alert filters (severity, limit) and log search | Conceptual overlap with Phase 6. Cerberus alerts come from SQLite through application services, not HTTP plus Elasticsearch. |
| Constant-time API key compare, path checks, 64 KiB line cap, IP and username validation | Security patterns relevant to NFR-003. The mitigation actions themselves stay out of scope. |
| Console log format in `main.py` | Partial precedent for timestamps and levels. It does not meet FR-P2-006 (component, operation, sensitive-data restraint). |

---

## 1. Product definition

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| PC-01 | Desktop application only. | Presentation | Phase 1 | Not started. Conflict: prototype is a web/API service (C-01, C-06). | Desktop framework is an open Phase 0 decision. |
| PC-02 | Windows and Linux support. | Platform adapters | Phase 0, enforced from Phase 1 | Not started. Prototype runs where Python and Docker run; it has no Windows Event Log or desktop packaging. | Exact OS versions are an open Phase 0 decision (FR-P0-002). |
| PC-03 | Local-first storage. | DatabaseRepository | Phase 2 | Not started. Conflict: Elasticsearch and Splunk (C-05). | None beyond Phase 2. |
| PC-04 | SQLite is the initial persistence solution. | DatabaseRepository | Phase 2 | Not started. | Database library selected in Phase 0. |
| PC-05 | No mandatory cloud backend. | External integration | All phases | Not started. Conflict: Gemini, Elasticsearch, and Splunk are part of the prototype pipeline (C-01, C-04). | Optional online reputation and updates stay optional. |
| PC-06 | Online reputation services are optional. | IReputationProvider | Phase 0 contract; use only when a later approved feature needs it | Not started. | Provider is not named in the SRS. Do not invent one. |
| PC-07 | Platform-specific functionality uses isolated adapters. | Windows and Linux adapters | Phase 0 boundaries; Phase 4 and Phase 7 implementations | Not started. | FR-P0-005 privilege boundaries. |
| PC-08 | Privileged operations do not execute from UI components. | QuarantineManager and platform services | Phase 7; boundary documented in Phase 0 | Not started. | Quarantine privilege model is an open decision before Phase 7. |
| PC-09 | Detection results distinguish confirmed evidence, suspicious behavior, and inconclusive results. | MalwareScannerEngine, ThreatDetectionEngine | Phase 3 and Phase 5 | Not started. Prototype alerts do not use these classifications. | FR-P3-006 and FR-P5-005. |
| NG-01 | No mobile applications. | — | Out of scope | Preserved as a non-goal. | Do not add. |
| NG-02 | No web clients. | Presentation | Out of scope | Conflict if Streamlit or a browser UI is reused as Cerberus (C-06). | Desktop UI only. |
| NG-03 | No enterprise endpoint fleet management. | — | Out of scope | Prototype is single-deployment, not a fleet manager. Still not Cerberus. | Do not add. |
| NG-04 | No remote administration. | — | Out of scope | Conflict: prototype API is a remote control surface. | Cerberus remains local desktop. |
| NG-05 | No kernel drivers. | — | Out of scope | Prototype has none. | Do not add. |
| NG-06 | Not a complete replacement for enterprise SIEM products. | — | Out of scope | Prototype README and Splunk/Elasticsearch positioning conflict with this non-goal if carried forward (C-01). | Scope stays the SRS feature list. |
| NG-07 | No unvalidated automatic remediation. | Quarantine Services | Phase 7 is confirmed response only | Conflict: `AutomatedMitigator` (C-03). | Do not port. |
| NG-08 | No consumer-oriented simplified mode. | Presentation | Phase 1 | Not started. | UI stays technical. |

Product capabilities in Section 2 (scan, hash, malware integration, host events, imported logs, rules, alerts, investigation, quarantine, reporting) are specified by the phase requirements below.

---

## 2. Architectural requirements

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| ARCH-01 | Layered modular architecture. | All layers | Phase 0 document; built across phases | Not started. Prototype layering does not match Section 3 (C-02). | Phase 0 deliverable: architecture document and dependency diagram. |
| ARCH-02 | Layer 1 presentation: Dashboard, File Scanner, Alerts, Activity, Log Analysis, Investigations, Quarantine, Reports, Settings. No direct database, privileged operations, or detection logic in the UI. | Presentation | Phase 1 shell; behavior in later phases | Not started. | FR-P1-002. |
| ARCH-03 | Layer 2: Log Pipeline Manager, parsers, threat detection, malware scanner, alert/incident controller, investigation, quarantine, reporting. | Business logic | Phases 3–8 | Not started. Prototype `SIEMEngine` is a different orchestration (LLM, ML, ES, Splunk, auto-mitigation). | Interfaces in FR-P0-003. |
| ARCH-04 | Layer 3: repository, SQLite connections, migrations, configuration, rule loading, retention. | Data access | Phase 2 | Not started. | FR-P2-007 retention policy is an open decision. |
| ARCH-05 | Layer 4: Windows Event Log, Linux logging, filesystem, file-detection engine, optional reputation, update provider. | External integration | Phases 3, 4, 8; contracts in Phase 0 | Not started. | Engines, sources, and update provider are open decisions. |
| ARCH-06 | Dependencies flow toward application services and abstractions. UI uses services, not repositories. | All | Phase 0 design; enforced in implementation | Not started. | — |
| ARCH-07 | Platform-specific functionality is behind interfaces. | Adapters | Phase 0 | Not started. | — |
| ARCH-08 | Detection engine is independent of presentation. | ThreatDetectionEngine, MalwareScannerEngine | Phases 3 and 5 | Not started. Prototype rule engine is UI-independent; that property is reference only. | — |
| ARCH-09 | Security-sensitive operations return explicit result objects and handle errors. | Scanner, quarantine, collectors, updates | Phases 3, 4, 7, 8 | Not started. | FR-P0-005. |
| COMP-01 | Independent module `LogEvent`. | Data model | Phase 2 entity; Phase 4 population | Not started. Prototype uses loose log dicts. | FR-P2-003 field list. |
| COMP-02 | Independent module `SecurityAlert`. | Data model | Phase 2; Phase 5–6 behavior | Not started. Prototype alert dict is a different shape (rule name, severity, source log). | — |
| COMP-03 | Independent module `ScanResult`. | Data model | Phase 2; Phase 3 behavior | Not started. No scanner in the prototype. | — |
| COMP-04 | Independent module `FileMetadata`. | Data model | Phase 2; Phase 3 collection | Not started. | — |
| COMP-05 | Independent module `DetectionRule`. | Data model | Phase 2; Phase 5 loading | Not started. Prototype rules are callables without id, version, enabled flag, or stored definition. | Rule format open before Phase 5. |
| COMP-06 | Independent module `Investigation`. | Data model | Phase 2; Phase 6 behavior | Not started. | — |
| COMP-07 | Independent module `QuarantineRecord`. | Data model | Phase 2; Phase 7 behavior | Not started. | — |
| COMP-08 | `BaseLogParser`, `WindowsLogParser`, `LinuxLogParser`. | Log parsers | Phase 4 | Not started. Prototype parser is a single file-tail heuristic, not platform parsers. | Approved formats and event sources. |
| COMP-09 | `LogPipelineManager`. | Log pipeline | Phase 4 | Not started. `SIEMEngine` is reference only and includes out-of-scope stages. | — |
| COMP-10 | `ThreatDetectionEngine`. | Detection | Phase 5 | Reference only: `RuleEngine` evaluates frequency rules and is unit-tested. It does not meet rule schema, provenance, evidence, or persistence requirements. | Rule format. |
| COMP-11 | `MalwareScannerEngine`. | File detection | Phase 3 | Not started. | Malware engine approval. |
| COMP-12 | `AlertIncidentController`. | Alerts | Phase 5 generation; Phase 6 workflow | Not started. API alert listing is reference only. | — |
| COMP-13 | `DatabaseRepository`. | Persistence | Phase 2 | Not started. `ElasticsearchStorage` conflicts (C-05). | — |
| COMP-14 | `QuarantineManager`. | Response | Phase 7 | Not started. Mitigation module conflicts (C-03). | Privilege model. |
| COMP-15 | `ReportGenerator`. | Reporting | Phase 8 | Not started. | Export formats prioritized as CSV and JSON. |
| IFACE-01 | Contracts: `IFileScanner`, `IEventCollector`, `ILogParser`, `IDetectionEngine`, `IAlertRepository`, `IQuarantineManager`, `IReportGenerator`, `IReputationProvider`. | Interfaces | Phase 0 | Not started. This is FR-P0-003. | Language and framework first. |

---

## 3. Global development requirements

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| GDR-001 | Implement only the current approved phase. | Process | All | In force. This inspection does not implement Phase 0. | Wait for approval between phases (Section 17). |
| GDR-002 | No fake operational results. Test fixtures only in identified test environments. | All | All | Prototype mitigation is explicitly mock. It must not be shown as Cerberus security action. | — |
| GDR-003 | Every implemented feature performs its documented operation. | All | All | Not started. | — |
| GDR-004 | Errors are explicit and logged. | All services | From Phase 2 logging; applied in every phase | Not started. | FR-P2-006. |
| GDR-005 | Modular services, interfaces, and clear responsibilities. | All | Phase 0 onward | Not started. | — |
| GDR-006 | Every business-logic module has automated tests. | Test suite | Each implementation phase | Prototype tests cover rule engine and SIEM engine lifecycle only. | Phase 0 testing strategy. |
| GDR-007 | Each phase updates technical documentation and installation instructions. | Docs | Each phase | SRS exists. No Cerberus install guide. Prototype README describes Docker, Elasticsearch, and Splunk. | — |
| GDR-008 | Platform-specific code must not break the other supported OS. | Adapters | Phase 1 onward | Not started. | OS version matrix. |
| GDR-009 | Least privilege, safe filesystem handling, input validation, secure process execution. | Security boundaries | Phase 0 document; enforced later | Not started. Prototype has validation patterns (reference only). | FR-P0-005. |
| GDR-010 | A phase is complete only when mandatory acceptance criteria pass. | Process | Each phase | No phase is complete. | — |

---

## 4. Phase 0 — Requirements and architecture finalization

Objective: technical foundation before implementation. No Phase 0 deliverable exists.

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FR-P0-001 | Finalize language, desktop framework, UI framework, database library, logging framework, testing framework, and packaging. Must support Windows and Linux. | Foundation | Phase 0 | Open decision. Prototype Python/FastAPI/Streamlit/pytest/Docker is not an approval (C-07). | Do not invent the decision. Recommend, then wait for approval. |
| FR-P0-002 | Document supported OS versions and platform-specific capabilities. | Foundation | Phase 0 | Open decision. | Exact Windows and Linux versions. |
| FR-P0-003 | Define the eight interfaces listed in IFACE-01. | Interfaces | Phase 0 | Not started. | Depends on FR-P0-001. |
| FR-P0-004 | Initial database schema, entity relationships, and migration strategy. | DatabaseRepository | Phase 0 design; Phase 2 implementation | Not started. | Entity fields in FR-P2-003. Retention policy still open; schema must not pretend it is final if retention is unresolved. |
| FR-P0-005 | Document which operations need elevated privileges and how they are isolated. | Security boundaries | Phase 0 | Not started. | Quarantine privilege model is required before Phase 7, but the boundary must be documented in Phase 0. |
| DEL-P0 | Deliverables: architecture document, technology stack decision, component dependency diagram, database ERD, interface specifications, project folder structure, testing strategy. | Docs | Phase 0 | Not started. | Blocked on approval of open decisions. |
| AC-P0-01 | All required technologies are selected. | Foundation | Phase 0 | Not met. | FR-P0-001. |
| AC-P0-02 | Architecture responsibilities are documented. | Foundation | Phase 0 | Not met. | C-02. |
| AC-P0-03 | Platform-specific boundaries are defined. | Foundation | Phase 0 | Not met. | FR-P0-002, FR-P0-005. |
| AC-P0-04 | All major component interfaces are documented. | Foundation | Phase 0 | Not met. | FR-P0-003. |
| AC-P0-05 | No unresolved architectural dependency prevents Phase 1. | Foundation | Phase 0 | Not met. Language, UI framework, and folder structure still block Phase 1. | Section 18. |

---

## 5. Phase 1 — Desktop foundation and user interface

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FR-P1-001 | Application starts on supported Windows and Linux systems. | Presentation | Phase 1 | Not started. | Phase 0 stack and OS matrix. |
| FR-P1-002 | Navigation: Dashboard, File Scanning, Alerts, Activity, Log Analysis, Investigations, Quarantine, Reports, Settings. | Presentation | Phase 1 | Not started. | — |
| FR-P1-003 | Dashboard sections: monitoring status, recent findings, active scans, component health, recent activity, system information. Real service data, or an explicit unavailable state. | Dashboard | Phase 1 layout; live data as services appear | Not started. Streamlit charts are not this dashboard (C-06). | GDR-002. Health details complete in FR-P8-005. |
| FR-P1-004 | Reusable navigation, tables, search, filters, status and severity indicators, dialogs, confirmation dialogs, notifications, loading and error states. | UI component library | Phase 1 | Not started. | Design system is required by FR-P1-007 but is not attached to the SRS. |
| FR-P1-005 | Navigate between implemented sections without restart. | Presentation | Phase 1 | Not started. | — |
| FR-P1-006 | Every data-driven screen supports initial, loading, empty, success, and error states. | Presentation | Phase 1 | Not started. | — |
| FR-P1-007 | Approved design system: spacing, typography, colors, responsive desktop layouts. | Presentation | Phase 1 | Not started. No approved design system is in the repository. | Question: where is the approved design system, if one exists outside this workspace? |
| AC-P1-01 | Application launches. | Presentation | Phase 1 | Not met. | — |
| AC-P1-02 | All navigation items work and no path is broken. | Presentation | Phase 1 | Not met. | — |
| AC-P1-03 | All pages have initial layouts and a consistent design system. | Presentation | Phase 1 | Not met. | FR-P1-007. |
| AC-P1-04 | No fake security functionality is presented as operational. | Presentation | Phase 1 | Not met because the app does not exist. Constraint applies immediately once UI exists. | GDR-002. |

---

## 6. Phase 2 — Database and core application services

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FR-P2-001 | Initialize a local SQLite database. | DatabaseRepository | Phase 2 | Not started. | Phase 0 schema. |
| FR-P2-002 | Versioned migrations for schema changes. | DatabaseRepository | Phase 2 | Not started. | Migration strategy from FR-P0-004. |
| FR-P2-003 | Entities and required fields: LogEvent, SecurityAlert, ScanResult, FileMetadata, DetectionRule, Investigation, QuarantineRecord, as listed in the SRS. | Data model | Phase 2 | Not started. | Investigation linkage fields beyond the listed columns are implied by FR-P2-005 and need an explicit schema in Phase 0. |
| FR-P2-004 | Repository per persistent entity with defined CRUD and query methods. | Repositories | Phase 2 | Not started. | Interface `IAlertRepository` is only one of the required repositories. |
| FR-P2-005 | Explicit validated relationships: events–alerts, scans–file metadata, alerts–investigations, alerts–quarantine, investigations–events. | Data model | Phase 2 | Not started. | — |
| FR-P2-006 | Application logging with timestamp, level, component, operation, and error details. No unnecessary sensitive data. | Logging | Phase 2 | Reference only: prototype console logs have time, level, and logger name. | Logging framework chosen in Phase 0. |
| FR-P2-007 | Configurable retention after retention requirements are finalized. | Data retention | Phase 2 | Open decision. Do not invent a retention period. | Section 18. |
| AC-P2-01 | Database initializes and migrations work. | DatabaseRepository | Phase 2 | Not met. | — |
| AC-P2-02 | Repositories pass automated tests. | Repositories | Phase 2 | Not met. | GDR-006. |
| AC-P2-03 | Data persists after restart. Invalid records are rejected. Database errors do not unexpectedly crash the application. | DatabaseRepository | Phase 2 | Not met. | NFR-001. |

---

## 7. Phase 3 — File scanner and malware detection

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FR-P3-001 | User selects a file or a folder. | File Scanner, filesystem adapter | Phase 3 | Not started. | — |
| FR-P3-002 | Recursive folder scan honoring exclusions and permissions. | MalwareScannerEngine | Phase 3 | Not started. | FR-P3-010. |
| FR-P3-003 | Collect file name, full path, size, extension, modification time, SHA-256. | FileMetadata | Phase 3 | Not started. | Created time is on the entity (FR-P2-003) but not in this collection list. Schema should store creation time when the platform provides it, without claiming it was scanned if it was not collected. |
| FR-P3-004 | Streaming SHA-256 for large files. | MalwareScannerEngine | Phase 3 | Not started. | — |
| FR-P3-005 | Approved detection engine behind `IFileScanner`, returning target, result, name or signature, source, error, and completion status. | IFileScanner | Phase 3 | Open decision. No engine is approved. Prototype has no file malware scanner. | Section 18. Integration mechanism approved in Phase 0. |
| FR-P3-006 | Classify known malicious, suspicious, clean per the engine, inconclusive, scan error, skipped or unsupported. An error is never clean. | MalwareScannerEngine | Phase 3 | Not started. | Depends on engine semantics. |
| FR-P3-007 | Progress: discovered, processed, current target, progress, threats, errors. | File Scanner UI and scanner service | Phase 3 | Not started. | UI must call the service, not implement detection. |
| FR-P3-008 | Persist completed and failed scans. | ScanResult | Phase 3 | Not started. | FR-P2-001. |
| FR-P3-009 | Safe cancellation of a running scan. | MalwareScannerEngine | Phase 3 | Not started. | — |
| FR-P3-010 | Configurable exclusions, validated and visible. | Settings and scanner | Phase 3 behavior; settings UI also in Phase 8 | Not started. | FR-P8-004. |
| AC-P3-01 | Real files scan; hashes match an independent SHA-256; results come from the approved engine; history persists; cancel works; permission errors are reported; a failed scan cannot look clean. | MalwareScannerEngine | Phase 3 | Not met. | Approved engine. No live malware samples outside an isolated authorized environment (Section 16). |

---

## 8. Phase 4 — Event collection and log ingestion

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FR-P4-001 | `IEventCollector` with a separate adapter per platform. | Event collectors | Phase 4 | Not started. | — |
| FR-P4-002 | Windows collection from approved channels and categories, explicitly documented. | WindowsLogParser, Windows adapter | Phase 4 | Open decision. | Section 18. |
| FR-P4-003 | Linux collection from approved sources. systemd journal or configured syslog files are candidates, subject to Phase 0 validation. | LinuxLogParser, Linux adapter | Phase 4 | Open decision. Prototype file tail can read a syslog path if configured. That is reference only, not an approved adapter. | Section 18. |
| FR-P4-004 | Normalize into `LogEvent`. Preserve raw event when permitted. | Log pipeline, parsers | Phase 4 | Reference only: collector keeps a raw line and a parsed dict, not a `LogEvent`. | Privacy and raw retention. |
| FR-P4-005 | Provenance: platform, source name, collection timestamp, original timestamp when available, collection status. | LogEvent | Phase 4 | Not started. Prototype log dict is not this provenance model. | — |
| FR-P4-006 | User selects supported log files for analysis. | Log Analysis | Phase 4 | Reference only: sources are configured paths, not a desktop file selection flow. | Approved formats. |
| FR-P4-007 | Only explicitly approved formats. Each parser validates, parses supported records, rejects malformed records safely, preserves raw records where appropriate, and returns structured errors. | BaseLogParser and format parsers | Phase 4 | Open decision. Prototype JSON / CLF heuristic / passthrough is not an approved format list. Passthrough of unparsed lines would violate “approved formats only” if copied forward. | Section 18. |
| FR-P4-008 | Import summary: encountered, parsed, rejected, skipped, findings if applicable, errors. | Log Analysis | Phase 4 | Not started. | — |
| FR-P4-009 | Persist normalized events in SQLite. | DatabaseRepository | Phase 4 | Not started. Prototype persists to Elasticsearch. | Phase 2. |
| FR-P4-010 | Monitoring health: collector status, last success, errors, missing permissions, unsupported sources. | Activity, Dashboard | Phase 4 | Reference only: API health check is process health, not collector provenance. | FR-P8-005. |
| AC-P4-01 | Windows and Linux adapters are independent. Supported logs parse. Malformed records do not crash the app. Summaries are accurate. Events persist and can be retrieved. Monitoring failures are visible. | Collectors and parsers | Phase 4 | Not met. | Approved sources and formats. Cross-platform tests (Section 16). |

---

## 9. Phase 5 — Threat detection engine

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FR-P5-001 | `ThreatDetectionEngine` independent of the UI. | ThreatDetectionEngine | Phase 5 | Reference only: `RuleEngine.evaluate` has no UI dependency. | Must be re-specified to the SRS result model. |
| FR-P5-002 | Load rules from a validated configuration. Fields: id, name, description, severity, event category, conditions, enabled/disabled, version. | DetectionRule | Phase 5 | Open decision. Prototype rules are hardcoded callables with name, condition, threshold, window, and group-by. Severity is fixed to high. No version, category, or enabled flag. | Rule format must be approved. Do not invent the format. |
| FR-P5-003 | Evaluate rules against normalized `LogEvent` records. | ThreatDetectionEngine | Phase 5 | Reference only: evaluation is against loose dicts. | Phase 4 event model. |
| FR-P5-004 | Result contains rule id, rule name, matched event IDs, detection timestamp, severity, evidence, explanation, and confidence or classification where defined. | ThreatDetectionEngine | Phase 5 | Not started. Prototype alert has rule name, count, window, message, and source log. It does not attach matched event IDs from SQLite or a separate explanation field. | — |
| FR-P5-005 | Provenance classes: known-malicious match, heuristic detection, suspicious activity, collection error, inconclusive. Do not conflate them. | ThreatDetectionEngine | Phase 5 | Not started. | How frequency rules map onto these classes must be decided with the rule format. |
| FR-P5-006 | Defined deduplication so repeated identical events do not create uncontrolled duplicate alerts. Original events remain stored. | ThreatDetectionEngine, AlertIncidentController | Phase 5 | Reference only: the prototype clears the sliding window after a fire. That is one mechanism, not an approved deduplication policy, and it drops in-memory timestamps rather than preserving stored events. | Deduplication policy is not in Section 18 by name. It still must be defined before implementation. |
| FR-P5-007 | Test mechanism for rules against representative sample events. | ThreatDetectionEngine | Phase 5 | Reference only: pytest covers brute force and window expiry. | — |
| FR-P5-008 | Every rule has a human-readable explanation of what it detects and which evidence supports the result. | DetectionRule | Phase 5 | Not started. Default rules have no stored explanation beyond the alert message. | — |
| FR-P5-009 | Valid detections are passed to `AlertIncidentController`. | AlertIncidentController | Phase 5 | Not started. Prototype routes alerts to storage, Splunk, and the mitigator. | C-03, C-05. |
| AC-P5-01 | Rules load and validate, can be enabled and disabled, matching events produce reproducible findings, non-matching events do not, evidence is attached, logic runs without the UI, tests cover positive and negative cases. | ThreatDetectionEngine | Phase 5 | Not met. Prototype tests are positive-path and window-expiry only. | Approved rule format. |

---

## 10. Phase 6 — Alert management and investigation

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FR-P6-001 | List alerts with title, severity, detection type, source, timestamp, status. | Alerts UI, AlertIncidentController | Phase 6 | Reference only: API returns stored alerts with a severity filter. Fields and UI do not match. | Phase 2 and Phase 5. |
| FR-P6-002 | Filters: time range, severity, detection source, detection type, status, event category. | Alerts | Phase 6 | Not started. Prototype severity query is a subset. | — |
| FR-P6-003 | Search approved alert fields. | Alerts | Phase 6 | Not started. Which fields are approved is not listed beyond the alert model. | Confirm searchable fields during Phase 6 design without adding new product scope. |
| FR-P6-004 | Details: description, rule, evidence, events, files, provenance, recommended investigation steps. | Alerts | Phase 6 | Not started. | Recommended steps must come from rule or product content, not fabricated correlation. |
| FR-P6-005 | Statuses: New, Under Investigation, Resolved, False Positive. Record transitions. | AlertIncidentController | Phase 6 | Not started. | — |
| FR-P6-006 | Create an investigation from an alert. | Investigation services | Phase 6 | Not started. | — |
| FR-P6-007 | Associate events and alerts with an investigation. | Investigation services | Phase 6 | Not started. | FR-P2-005. |
| FR-P6-008 | Chronological event timeline. | Investigations | Phase 6 | Not started. | Actual event timestamps. |
| FR-P6-009 | Group findings only when a defined, defensible relationship exists. Each correlation states its basis. | Investigation services | Phase 6 | Open decision. | Correlation criteria required before Phases 5–6. Do not invent relationships. |
| FR-P6-010 | Audit history of investigation and alert-status changes. | Data access | Phase 6 | Not started. | Audit entity is not in the FR-P2-003 list. Phase 0 schema should reserve it so Phase 6 does not require an unplanned redesign. |
| AC-P6-01 | Alerts come from persistent storage. Filters are correct. Evidence is accessible. Investigation links persist. Timelines use real timestamps. Unsupported correlations are not fabricated. | Alerts and investigations | Phase 6 | Not met. | FR-P6-009. |

---

## 11. Phase 7 — Quarantine and restoration

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FR-P7-001 | Only files meeting documented eligibility requirements can be quarantined. | QuarantineManager | Phase 7 | Not started. Eligibility rules are not written yet. | Document eligibility before implementation. Do not invent silent rules. |
| FR-P7-002 | Explicit confirmation that names the file and the action. | Quarantine UI | Phase 7 | Not started. | FR-P1-004 confirmation dialog. |
| FR-P7-003 | Application-controlled quarantine directory, collision-resistant storage ids, identity check before isolation, no accidental overwrite, restoration metadata, restricted access, partial and failed operations reported. | QuarantineManager | Phase 7 | Not started. | — |
| FR-P7-004 | Hash the file before and after quarantine and verify. | QuarantineManager | Phase 7 | Not started. | FR-P3-004 hashing approach. |
| FR-P7-005 | List original filename, original location, time, hash, related alert, operation status. | Quarantine UI | Phase 7 | Not started. | — |
| FR-P7-006 | Explicit confirmation before restore. Verify integrity. Handle destination conflicts. | QuarantineManager | Phase 7 | Not started. | — |
| FR-P7-007 | Privileged operations stay behind the approved platform service. The UI never runs privileged commands. | Platform service | Phase 7 | Open decision. | Quarantine privilege model. |
| FR-P7-008 | Store successful and failed quarantine and restoration operations. | QuarantineRecord | Phase 7 | Not started. | — |
| AC-P7-01 | Eligible files quarantine. Identity and integrity are verified. Restore works. Destination conflicts are safe. Failed operations do not report success. Unauthorized access to quarantine data is prevented. | QuarantineManager | Phase 7 | Not met. | Privilege model and eligibility rules. |

---

## 12. Phase 8 — Reporting, settings, and final integration

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FR-P8-001 | Technical reports may include scan summaries, findings, alert details, event summaries, investigation information, and quarantine history. | ReportGenerator | Phase 8 | Not started. | Reports use persisted data only. |
| FR-P8-002 | Approved export formats. Initial priority is CSV and JSON. PDF only after validation. | ReportGenerator | Phase 8 | Not started. CSV and JSON are the SRS priority, not an extra invention. | PDF remains unapproved until validated. |
| FR-P8-003 | Export selected records or a filtered dataset. | ReportGenerator | Phase 8 | Not started. | Phase 6 filters. |
| FR-P8-004 | Settings: monitoring, scan exclusions, detection rules, retention, privacy, optional online integrations, update configuration. | Settings | Phase 8 | Not started. Prototype `.env` is process configuration, including mandatory cloud credentials. That conflicts with optional online use. | Retention policy. Update provider. |
| FR-P8-005 | Health of database, file scanner, event collectors, log parsers, detection engine, and update integration. | Dashboard, Settings | Phase 8 | Not started. | Must report real status, including unavailable. |
| FR-P8-006 | Authenticated update verification and safe installation. Provider and distribution approved before implementation. | Update provider | Phase 8 | Open decision. | Section 18. Do not invent a provider. |
| FR-P8-007 | Installation packages for supported Windows and Linux environments. | Packaging | Phase 8 | Not started. | Packaging approach is selected in Phase 0 and produced here. |
| FR-P8-008 | End-to-end workflow: file or event source, collection or scanning, normalization, detection, alert, investigation, response, reporting. | All | Phase 8 | Not started. | All previous phases. |
| AC-P8-01 | Reports contain real persisted data. Exports are valid. Settings survive restart. Health is accurate. Update authenticity is verified. Both operating systems pass release testing. No critical integration test fails. | All | Phase 8 | Not met. | Update provider and OS matrix. |

---

## 13. Non-functional requirements

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| NFR-001 | Unexpected errors must not lose previously persisted data. | DatabaseRepository | Phase 2 onward | Not started. | — |
| NFR-002 | Performance targets finalized on representative hardware and datasets. Benchmarks: startup, queries, hashing, scanning, ingestion, rule evaluation, alert filtering. | All measured modules | Targets may be drafted in Phase 0; measured in the phase that builds each operation | Open decision. No numbers exist. Do not invent targets. | Section 18. |
| NFR-003 | Least privilege, input validation, safe filesystem operations, secure process execution, protected quarantine storage, no embedded credentials, secure update verification. | Security | Phase 0 boundaries; implemented with the related feature | Not started. Prototype avoids hardcoded secrets via environment variables. That does not meet quarantine or update requirements. | — |
| NFR-004 | Local data stays local unless the user explicitly enables an online integration. | Settings, external integration | Phase 8 setting; enforced from the first online call | Conflict if Gemini, Elasticsearch, or Splunk are required (C-01, C-04). | Online features stay optional. |
| NFR-005 | Technical evidence, interpretation, and recommended actions are visually and semantically distinguishable. | Alerts, reports | Phases 6 and 8 | Not started. | — |
| NFR-006 | Modules are independently testable. | All business logic | Each phase | Not started. Prototype rule engine is independently tested (reference). | GDR-006. |
| NFR-007 | Platform-specific code is isolated. | Adapters | Phase 0 design; Phases 4 and 7 code | Not started. | ARCH-07. |
| NFR-008 | Monitoring and application errors are visible and diagnosable. | Logging, health | Phases 2, 4, and 8 | Not started. | FR-P2-006, FR-P4-010, FR-P8-005. |

---

## 14. Global workflows

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| WF-01 | File scan: select target, validate, metadata, SHA-256, detection engine, scan result, database, UI. | Scanner, repository, UI | Phase 3, displayed in Phase 1 shell | Not started. | Approved malware engine. |
| WF-02 | Monitoring: OS source, platform adapter, parser, pipeline, detection, alert controller, database, alerts UI. | Collectors through alerts | Phases 4–6 | Not started. Prototype path adds LLM, anomaly scoring, Elasticsearch, Splunk, and auto-mitigation, which are not this workflow. | Approved event sources. |
| WF-03 | Imported log: select file, validate format, parse, normalize, store, detect, show summary. | Parsers, pipeline | Phase 4–5 | Not started. | Approved formats. |
| WF-04 | Investigation: alert, evidence, related events, create investigation, timeline, status, report. | Investigation, reports | Phases 6 and 8 | Not started. | Correlation criteria. |
| WF-05 | Quarantine: eligible finding, confirmation, integrity check, isolation, database record, operation result. | QuarantineManager | Phase 7 | Not started. | Eligibility and privilege model. |

---

## 15. Testing strategy

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| TEST-01 | Unit tests for services, parsers, rules, repositories, and utilities. | Tests | Every implementation phase | Prototype has rule and engine tests only. | Phase 0 testing strategy names the framework. |
| TEST-02 | Integration tests for module communication and persistence. | Tests | From Phase 2 | Not started. | — |
| TEST-03 | Cross-platform tests of platform-specific behavior on Windows and Linux independently. | Adapters | Phases 4, 7, 8 | Not started. Current host is Linux. Windows execution is not available in this workspace. | OS matrix. |
| TEST-04 | Security tests: permission boundaries, path validation, file integrity, unsafe inputs. | Tests | Phases 3, 4, 7, 8 | Not started. | — |
| TEST-05 | Regression: previous phase tests run after significant changes. | Tests | Every phase after Phase 1 | Not started. | — |
| TEST-06 | End-to-end workflows with controlled fixtures and representative test files. | Tests | Phase 8, with partial flows earlier | Not started. | — |
| TEST-07 | Never use actual malicious samples outside an isolated, authorized test environment. | Test process | All | In force. | — |

---

## 16. Final acceptance

| ID | Description | Module | Phase | Status | Dependencies / questions |
|---|---|---|---|---|---|
| FA-01 | Launches on approved Windows and Linux versions. | Presentation | Phase 1 and Phase 8 | Not met. | OS versions. |
| FA-02 | Manual scanning performs real operations. | Scanner | Phase 3 | Not met. | — |
| FA-03 | File metadata and hashes are correct. | FileMetadata | Phase 3 | Not met. | — |
| FA-04 | Approved detection integration works. | IFileScanner | Phase 3 | Not met. | Engine approval. |
| FA-05 | Supported OS events are collected. | Event collectors | Phase 4 | Not met. | Source approval. |
| FA-06 | Supported imported logs are parsed. | Parsers | Phase 4 | Not met. | Format approval. |
| FA-07 | Detection rules generate reproducible findings. | ThreatDetectionEngine | Phase 5 | Not met. | Rule format. |
| FA-08 | Alerts expose traceable evidence. | Alerts | Phases 5–6 | Not met. | — |
| FA-09 | Users can investigate related events. | Investigations | Phase 6 | Not met. | — |
| FA-10 | Quarantine and restoration work safely. | QuarantineManager | Phase 7 | Not met. | — |
| FA-11 | Technical reports can be exported. | ReportGenerator | Phase 8 | Not met. | — |
| FA-12 | Monitoring failures and platform limitations are visible. | Health | Phases 4 and 8 | Not met. | — |
| FA-13 | Automated tests pass. | Tests | All phases | Not met for Cerberus. Prototype tests were not executed during this inspection. | — |
| FA-14 | All mandatory acceptance criteria are satisfied. | All | Phase 8 | Not met. | — |
| FA-NOTE | Acceptance does not claim comprehensive antivirus effectiveness or detection of all threats. | Product | Release | Binding constraint. | — |

---

## 17. Open decisions (SRS Section 18)

None of these are resolved in the repository. They must be documented and approved before the dependent work. They were not invented during this inspection.

| Decision | Required before | Current state |
|---|---|---|
| Programming language and desktop framework | Phase 0 | Unapproved. Prototype uses Python, FastAPI, and Streamlit for a different product. |
| Exact Windows and Linux versions | Phase 0 | Unapproved. |
| Malware detection engine and its integration mechanism | Phase 0 approval, Phase 3 implementation | Unapproved. |
| Windows event sources | Phase 4 | Unapproved. |
| Linux event sources | Phase 4 | Unapproved. systemd journal and syslog files are candidates named by the SRS, not a selection. |
| Imported-log formats | Phase 4 | Unapproved. |
| Detection-rule format | Phase 5 | Unapproved. |
| Correlation criteria | Phases 5–6 | Unapproved. |
| Quarantine privilege model | Phase 7 | Unapproved. Eligibility rules are also unspecified. |
| Update provider and distribution mechanism | Phase 8 | Unapproved. |
| Retention policy | Phase 2 | Unapproved. FR-P2-007 cannot be fully implemented until it is. |
| Performance targets | Phase 0–8 | Unapproved. No benchmark numbers exist. |

Additional questions that are not in Section 18 but block a faithful implementation:

| Question | Why it matters |
|---|---|
| Is there an approved design system outside this workspace? | FR-P1-007 requires one. None is in the repository. |
| Should the audit trail for FR-P6-010 be added to the Phase 0 ERD? | The Phase 2 entity list does not include an audit record. Adding the table during Phase 0 avoids a later schema surprise. This is a documentation choice, not a new feature. |
| Is creation time required at scan time? | `FileMetadata.created_at` is a Phase 2 field. FR-P3-003 does not list it. |
| What is the approved deduplication policy for FR-P5-006? | The SRS requires a defined mechanism and does not specify the algorithm. |
| What are the written quarantine eligibility rules for FR-P7-001? | The SRS requires them to be documented before files can be quarantined. |
| Should the prototype remain in this workspace as read-only reference? | Proposed yes (C-01). Needs confirmation before any file moves. |

---

## 18. Phase coverage check

| Phase | Requirement IDs | Cerberus implementation |
|---|---|---|
| 0 | FR-P0-001–005, architecture, interfaces, ERD, test strategy | Not started |
| 1 | FR-P1-001–007 | Not started |
| 2 | FR-P2-001–007 | Not started |
| 3 | FR-P3-001–010 | Not started |
| 4 | FR-P4-001–010 | Not started |
| 5 | FR-P5-001–009 | Not started |
| 6 | FR-P6-001–010 | Not started |
| 7 | FR-P7-001–008 | Not started |
| 8 | FR-P8-001–008 | Not started |
| Global | GDR-001–010, NFR-001–008, workflows, test strategy, final acceptance | Binding; not implemented |

No SRS functional requirement was dropped. Capabilities present only in the prototype (LLM enrichment, Isolation Forest, Splunk, Elasticsearch, automatic IP blocking, web dashboard, remote API) are not Cerberus requirements.

## 19. Inspection conclusion

Phase 0 implementation has not begun. The next authorized step, after approval of this matrix and of conflict resolutions C-01 through C-08, is Phase 0 documentation only: technology recommendation, OS matrix, interface specifications, ERD, privilege boundaries, dependency diagram, folder structure, and testing strategy. Phase 0 still may not invent the Section 18 decisions, and it does not authorize Phases 1–8.
