# Phase 3 Completion Report

**Phase:** 3 - File Scanner and Malware Detection
**Date:** 2026-12-08
**Status:** **Delivered, pending owner approval.** Phase 4 has not started.
**Prepared by:** Implementation agent, following `Cerberus_SRS.md` Section 17.

---

## 1. Summary

Phase 3 turns the scanning page into a real, working scanner. A user selects a file or
folder, the application walks it on a worker thread, streams SHA-256 for every file,
classifies each file with the approved ClamAV engine, shows live progress, supports
cancellation, and persists the scan and per-file results in SQLite.

The engine decision (ADR-009) was resolved by the owner: **ClamAV** via the local
`clamdscan`/`clamscan` command-line interface. Detection results only ever come from
that engine; there are no simulated detections. A permission, hashing, engine, or
timeout failure is recorded as `scan_error`, never as `clean`.

No detection-rule engine, event collection, alert workflow, quarantine action, report
export, or update mechanism from later phases was added.

---

## 2. Implemented features

### 2.1 Target selection (FR-P3-001)

- File/folder selector, path field with clear button, native browse dialog, and the
  existing drag-and-drop zone.
- The target kind is explicit (`ScanType.FILE` or `ScanType.FOLDER`) and validated
  before the scan starts.
- Invalid paths return an explicit `not_found`/`invalid_target` failure instead of
  starting an empty scan.

### 2.2 Recursive traversal (FR-P3-002)

- Folder targets are walked recursively by default; "Include subfolders" can turn
  recursion off (top-level files only).
- Directory entries are processed in deterministic name order.
- Symbolic links are skipped by default. With `follow_symlinks` enabled, resolved
  directory paths are tracked to prevent cycles.
- Permission failures while listing or inspecting are collected as `ScanIssue`
  records and counted in the scan's error count; the scan continues with the files it
  can read.

### 2.3 File metadata and hashing (FR-P3-003, FR-P3-004)

- Each finding stores full path, file name, size, lower-case extension, modification
  time, and change time.
- SHA-256 is computed by streaming 1 MiB chunks, so file size is not bounded by memory.
- The cancellation token is checked between chunks.
- Tests compare the result with `hashlib.sha256` over the same bytes and verify that
  the hash is independent of chunk size.

### 2.4 Detection integration (FR-P3-005, FR-P3-006)

- `LocalFileScanner` implements `IFileScanner`; detection is delegated to an injected
  `EngineClient`.
- `ClamAvClient` (in `integrations/clamav`) is the only adapter and is wired by
  `bootstrap.py`. It runs with a fixed argument list and no shell.
- Classification covers all six required verdicts:
  - `known_malicious` - ClamAV exit 1 with a parsed signature;
  - `suspicious` - available for engine classifications that are not definitive;
  - `clean` - ClamAV exit 0;
  - `inconclusive` - exit 1 without a parsable signature;
  - `scan_error` - exit 2+, timeout, missing binary, unreadable file, or engine
    exception;
  - `skipped` - over the configured size limit or an unsupported entry.
- Every detection records detection name, detection source (`clamav`), and error
  detail where applicable.

### 2.5 Progress (FR-P3-007)

The page shows discovered files, processed files, current target, threats, errors, and
a progress bar driven by `ProgressUpdate.fraction`. During traversal the bar is busy
because the final file count is not known yet; during processing it advances by
processed/discovered.

### 2.6 Scan history (FR-P3-008)

- `ScanService` writes a `running` scan row before scanning, persists each file result
  with its `scan_id`, and finalizes the row as `completed`, `failed`, or `cancelled`
  with counts and a summary.
- Selecting a history row loads its file metadata and verdicts into a detail table.
- Rows left `running` by a previous process are marked `failed` at startup
  ("Interrupted by application exit") instead of staying stuck.

### 2.7 Cancellation (FR-P3-009)

- The Cancel button sets a thread-safe `CancellationToken`.
- Traversal, hashing, and the per-file loop check it at safe points.
- The partial results collected so far are persisted and the scan is stored as
  `cancelled`.

### 2.8 Exclusions (FR-P3-010)

- Comma/newline/semicolon-separated glob patterns, editable on the scanning page and
  stored in `app_settings` under `scan.exclusions`.
- Patterns are validated: control characters, overly long values, non-strings, and the
  filesystem root are rejected with a visible message.
- Matching applies to path components (`node_modules`), target-relative paths
  (`sub/*.log`), suffixes, and full paths.
- The page lists the active exclusions; the scan summary reports how many entries were
  excluded.

### 2.9 Engine health and failure handling

- The page asks the engine for a `ComponentHealth` snapshot. If ClamAV is missing or
  unhealthy, Start is disabled and the tooltip/detail explains why; the rest of the
  application still works.
- ClamAV output is treated as untrusted text; only the signature after the final
  `": "` on a `... FOUND` line is used as a display name.
- A worker exception is caught, logged, converted to an `OperationResult`, and the
  running scan row is finalized as failed.

---

## 3. Files

**Source - scanner (application layer)**

- `src/cerberus/application/scanner/__init__.py`
- `src/cerberus/application/scanner/hashing.py` - streaming SHA-256, file times.
- `src/cerberus/application/scanner/exclusions.py` - validation, matching, labels.
- `src/cerberus/application/scanner/protocols.py` - `EngineClient` seam.
- `src/cerberus/application/scanner/local_scanner.py` - `LocalFileScanner`.
- `src/cerberus/application/scanning.py` - `ScanService` (run, persist, recover).
- `src/cerberus/application/config.py` - `scan.exclusions` key and accessors.
- `src/cerberus/application/container.py` - `ApplicationContext.scan_service`.
- `src/cerberus/application/ports.py` - scan persistence methods on `Store`.
- `src/cerberus/application/services.py` - `scan_files(scan_id)`.

**Source - engine adapter**

- `src/cerberus/integrations/clamav/__init__.py`
- `src/cerberus/integrations/clamav/client.py`

**Source - contracts and data**

- `src/cerberus/contracts/types.py` - `EngineDetection`, `ScanIssue`,
  `ScanReport.issues`.
- `src/cerberus/contracts/__init__.py` - exports.
- `src/cerberus/data/repositories/store.py` - `add_scan`, `update_scan`, `add_file`,
  `files_for_scan`.

**Source - composition and UI**

- `src/cerberus/bootstrap.py` - builds the ClamAV client, scanner, and scan service;
  runs interrupted-scan recovery.
- `src/cerberus/ui/pages/scanning.py` - full scanning workflow.
- `src/cerberus/ui/main_window.py` - shuts a running scan down on window close.

**Tests**

- `tests/unit/test_hashing.py`
- `tests/unit/test_exclusions.py`
- `tests/unit/test_scanner.py`
- `tests/unit/test_clamav.py`
- `tests/unit/test_scanning_service.py`
- `tests/gui/test_scanning_page.py`

**Documentation**

- `README.md`
- `docs/00-technology-stack.md` (ADR-009 resolved)
- `docs/05-project-structure.md`
- `docs/08-phase-plan.md`
- `docs/PHASE-3-REPORT.md`

---

## 4. Engine decision (ADR-009)

| Item | Decision |
|---|---|
| Engine | ClamAV, invoked as a local CLI process |
| Preferred binary | `clamdscan` when a daemon is present, otherwise `clamscan` |
| Licensing | ClamAV is GPL-2.0; invoked as an external executable, not linked |
| Signature updates | Managed by the OS (`freshclam` / distribution service) |
| Exit 0 | `clean` |
| Exit 1 with signature | `known_malicious` with the signature name |
| Exit 1 without signature | `inconclusive` |
| Exit 2 or other | `scan_error` with engine output |
| Timeout / missing binary | `scan_error`; health `unavailable` when missing |

ClamAV is not installed on the development host used for this phase, so the adapter was
verified against a faithful fake CLI that reproduces ClamAV's exit codes and output
format. A final smoke test with a real ClamAV binary and EICAR sample should be run on
the owner's machine before approval is final.

---

## 5. Tests and results

### Added coverage by area

| Area | Tests |
|---|---|
| Streaming hash, chunk independence, cancellation | `tests/unit/test_hashing.py` |
| Exclusion parsing, normalization, rejection, matching | `tests/unit/test_exclusions.py` |
| Recursive/non-recursive scans, metadata, exclusions, symlinks, size limit, engine failure, cancellation, permission errors, inspect | `tests/unit/test_scanner.py` |
| ClamAV exit-code mapping, signature parsing, health, missing binary, timeout | `tests/unit/test_clamav.py` |
| Scan persistence, threats, exclusions, cancellation, failed targets, recovery | `tests/unit/test_scanning_service.py` |
| Page empty state, exclusions persistence/validation, worker-thread scan, file details, DB error state | `tests/gui/test_scanning_page.py` |

### Quality gates

Commands run from the repository root:

```bash
.venv/bin/ruff check .
.venv/bin/mypy
.venv/bin/python -m pytest -q --cov
```

Results:

- `ruff check .`: **All checks passed.**
- `mypy`: **Success: no issues found in 89 source files.**
- `pytest -q --cov`: **246 passed**, coverage **90.92%** (85% gate).

The 189 Phase 0-2 tests remain green. `tests/gui` and `__main__.py` remain omitted from
coverage by `pyproject.toml`; every Phase 3 application/data/integration module is
measured (for example `local_scanner.py` 91%, `clamav/client.py` 91%,
`scanning.py` 84%).

---

## 6. Limitations and intentional exclusions

- **No real ClamAV binary on the development host.** The adapter is covered by a fake
  CLI; a live-engine smoke test remains for the owner's machine.
- **No alert creation from detections.** Findings are stored in `file_metadata`; the
  detection engine and alert workflow are Phases 5-6.
- **No quarantine action from results.** Restore/quarantine actions are Phase 7.
- **One scan at a time.** There is no job queue; Start is disabled while a scan runs.
- **Default symlink policy skips links.** Following links is available through the
  scanner API but is not exposed as a page control.
- **Exclusions are globs, not regular expressions.** Patterns apply to entries inside
  the chosen target.
- **ClamAV signature freshness is not checked by Cerberus.** Health reports the engine
  version; the operating system owns the database.
- **UI runs on Qt's main thread for painting only.** Traversal, hashing, and engine calls
  run in the worker thread.

---

## 7. Open decisions

| Decision | Needed before | Status |
|---|---|---|
| Retention policy (ADR-013) | operational data | Mechanism delivered; policy open |
| Event sources and log formats | Phase 4 | Open |
| Detection rule format/correlation | Phase 5-6 | Open |
| Quarantine privilege model | Phase 7 | Open |
| Update provider | Phase 8 | Open |
| Numeric performance budgets | Incremental | Methodology defined only |

ADR-009 (malware detection engine) is now resolved as ClamAV.

---

## 8. Acceptance criteria (FR-P3-001 to FR-P3-010)

| Requirement | Status | Evidence |
|---|---|---|
| FR-P3-001 Target selection | Met | File/folder selector, path field, browse dialog, drop zone |
| FR-P3-002 Recursive scanning | Met | Recursive traversal, exclusions, permission issues, cycle protection |
| FR-P3-003 File metadata | Met | Path, name, size, extension, mtime/ctime, SHA-256 persisted |
| FR-P3-004 File hashing | Met | Streaming 1 MiB SHA-256, chunk-independent, cancellation-aware |
| FR-P3-005 Detection integration | Met | `IFileScanner` + `ClamAvClient`; verdict, name, source, error, status |
| FR-P3-006 Detection classification | Met | All six verdicts; errors never map to clean |
| FR-P3-007 Scan progress | Met | Discovered, processed, current target, fraction, threats, errors |
| FR-P3-008 Scan history | Met | Completed/failed/cancelled rows persisted; interrupted recovery |
| FR-P3-009 Scan cancellation | Met | Token-based, partial results persisted as cancelled |
| FR-P3-010 Scan exclusions | Met | Configurable, validated, visible, applied and counted |

SRS Phase 3 acceptance criteria:

- [x] Real files can be scanned (engine-backed; fake CLI verified on this host).
- [x] Hashes match independently calculated SHA-256 values.
- [x] Detection results originate from the approved engine (no simulated detections).
- [x] Scan history persists.
- [x] Cancellation works.
- [x] Permission errors are reported.
- [x] A failed scan cannot produce a false clean result.

---

## 9. Approval

Phase 3 is delivered and awaiting owner approval. No Phase 4 work has begun. Phase 4
(event collection and log ingestion) depends on the open Linux event-source and
log-format decisions.
