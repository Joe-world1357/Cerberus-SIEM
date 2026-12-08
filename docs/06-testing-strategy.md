# 06 - Testing Strategy

**Phase:** 0 deliverable (GDR-006, Section 16)
**Status:** Active. Phase 0 suite passes 51 tests with 91% statement/branch coverage.

---

## 1. Objectives

1. Every business-logic module has automated tests (GDR-006).
2. A failed operation can never be reported as a successful or clean result.
3. Layer boundaries are enforced mechanically, not by convention alone.
4. Platform-specific behavior is tested through its adapter, not through the UI.
5. Previous phases keep passing after every change (regression).

---

## 2. Test levels

| Level | Scope | Tooling | Location |
|---|---|---|---|
| Unit | One entity, DTO, parser, rule, or service with fakes | pytest, Hypothesis | `tests/unit/` |
| Integration | Repositories + real SQLite, service collaboration | pytest, temporary XDG dirs | `tests/integration/` |
| GUI | Widgets, navigation, states, dialogs | pytest-qt, `QT_QPA_PLATFORM=offscreen` | `tests/gui/` |
| Security | Boundary abuse, malformed input, privilege checks | pytest + dedicated fixtures | `tests/security/` |
| Regression | Full suite on every change | pytest | all |
| End-to-end | Scan → detect → alert → investigate → respond → report | pytest + controlled fixtures | `tests/e2e/` |
| Performance | Startup, queries, hashing, ingestion, rule evaluation | benchmark harness | `tests/performance/` |
| Packaging | AppImage/deb launch and smoke test | shell + pytest | Phase 8 |

Unit tests must not require a display, network, or a real user profile. Integration tests
use temporary directories and an in-memory or temporary-file SQLite database.

---

## 3. Test data policy

- **No real malware** is committed or used outside an isolated, authorized test
  environment.
- Fixtures are small synthetic files and logs, stored under `tests/fixtures/` with a
  README that states they are non-operational.
- The EICAR test string may be used only in an explicitly marked, isolated Phase 3 test
  environment with owner approval; it must never be part of the normal unit suite.
- Fixtures never contain real credentials, personal data, or production logs.
- Tests that need a Qt display use the offscreen platform; tests that need a filesystem
  use `tmp_path`.

---

## 4. Current commands

```bash
# from the repository root (quote the path because it ends with a space)
cd "/path/to/Cerberus SIEM "

.venv/bin/ruff check .
.venv/bin/mypy
.venv/bin/python -m pytest
.venv/bin/python -m pytest --cov --cov-report=term-missing
```

CI runs the same commands with `QT_QPA_PLATFORM=offscreen`.

---

## 5. Coverage policy

- Global gate: **85%** (`fail_under = 85`), measured with branch coverage.
- Phase 0 result: **91.35%** (contracts, entities, results).
- Phase 1+ raises the gate for business logic to **90%** and requires 100% coverage of
  classification decisions (clean / suspicious / malicious / inconclusive / error /
  skipped).
- UI widget coverage is measured but not used as a proxy for behavior. Critical flows
  need GUI or end-to-end tests.
- Placeholder packages with no behavior are excluded from the coverage total.

Coverage is a floor, not a goal: a branch that returns a wrong verdict is a defect even
at 100% line coverage.

---

## 6. Markers and selection

| Marker | Meaning |
|---|---|
| `unit` | Isolated, fast, no external services |
| `integration` | Uses SQLite or filesystem |
| `security` | Boundary/abuse test |
| `gui` | Requires Qt (offscreen) |
| `slow` | Long-running (scan/ingest/benchmark) |

Example: `pytest -m "unit and not slow"`.

---

## 7. Phase test obligations

| Phase | Mandatory tests |
|---|---|
| 0 | Contract conformance, DTO invariants, entity validation, architecture edges, schema DDL |
| 1 | Launch/navigation, all nine sections, state machine (initial/loading/empty/success/error), reusable components, theme tokens, no fake data |
| 2 | Migration up/down, parity with reference DDL, CRUD for every repository, relationships, invalid records, persistence across restart, DB error handling, retention (when approved) |
| 3 | Hash matches `sha256sum`, recursive traversal, exclusions, symlink policy, permission errors, cancellation, progress, scan history, every verdict class, "error never clean" |
| 4 | Linux collector formats/sources, normalization/provenance, malformed records, oversized logs, encoding, processing summary accuracy, event persistence, missing permissions, partial collection |
| 5 | Rule load/validate/enable/disable, positive/negative matches, evidence, explanation, provenance separation, dedup, reproducibility, UI independence |
| 6 | Alert list/filter/search, evidence retrieval, status transitions + history, investigation links, chronological timeline, correlation basis, audit |
| 7 | Eligibility, confirmation, hash before/after, collision avoidance, overwrite protection, restore conflicts, failed-move recovery, helper injection attempts, quarantine permissions |
| 8 | CSV/JSON validity, real-data-only exports, filtering, settings persistence, component health accuracy, update signature failure, packaging smoke tests, full workflow |

---

## 8. Security tests (minimum)

- Path traversal and symlink escape in scan, import, quarantine, restore, and export.
- TOCTOU: file changes between hash and quarantine.
- Confirmation bypass: `confirmed=False` cannot quarantine or restore.
- Subprocess argument injection: no shell interpretation.
- SQL injection through search/filter values (parameterized queries).
- CSV formula injection in exports.
- Oversized/malformed logs and rules do not crash or exhaust memory.
- Missing permissions surface as health errors, not empty success.
- A scan error, collection error, or inconclusive result never becomes "clean"/"malicious".

---

## 9. Performance methodology

Numeric targets are **not yet approved** (SRS Section 18). Phase 0 defines the
measurement method; the owner approves budgets once representative hardware and datasets
exist.

Measure and record:

| Scenario | Metric |
|---|---|
| Application startup | cold and warm time to interactive |
| Database | p50/p95 query time for alert list, filter, event lookup |
| File hashing | MB/s for 1 MiB, 100 MiB, 1 GiB files |
| Folder scan | files/s and overhead per file (excluding engine time) |
| Log ingestion | records/s and peak memory for 10k/100k records |
| Rule evaluation | events/s per rule set |
| Alert filtering | p95 with 10k/100k alerts |
| UI | no main-thread operation > 100 ms during background work |

Hardware, OS, Python version, dataset size, and warm/cold state are recorded with every
benchmark. Regressions above an approved threshold fail the phase.

---

## 10. CI outline (Phase 1)

```yaml
strategy:
  matrix:
    os: [ubuntu-22.04, ubuntu-24.04]
    python: ["3.12", "3.13"]
steps:
  - install: python -m pip install -e ".[dev,gui]"
  - lint: ruff check .
  - types: mypy
  - tests: QT_QPA_PLATFORM=offscreen pytest --cov --cov-fail-under=85
```

Phase 8 adds packaging jobs and a clean-environment smoke test (launch the AppImage, open
the main window, exit non-zero on failure).

---

## 11. Defect and regression rules

1. Every defect gets a failing test before the fix.
2. A phase is not complete while any previous-phase test fails.
3. Flaky tests are quarantined and fixed; they are not retried into green.
4. Test doubles stay in `tests/`; production code never imports them.
5. A skipped test requires a reason and an owner; silent skips are treated as failures in
   review.
