# 02 - Component Contracts

**Phase:** 0 (FR-P0-003, ARCH-09)
**Executable source:** `src/cerberus/contracts/` and `src/cerberus/domain/entities.py`.
**Status:** Defined and validated by `tests/unit/test_contracts.py` and
`tests/unit/test_types.py`.

The eight interfaces below are the mandatory boundaries from FR-P0-003. Business logic
depends on these protocols, never on concrete repositories or platform adapters.
Implementations are injected by the composition root.

---

## 1. Interface catalog

| Interface | Implemented by | Phase | Primary requirements |
|---|---|---|---|
| `IFileScanner` | `MalwareScannerEngine` | 3 | FR-P3-001 to FR-P3-010 |
| `IEventCollector` | Linux collector adapter | 4 | FR-P4-001 to FR-P4-005, FR-P4-010 |
| `ILogParser` | `BaseLogParser` subclasses | 4 | FR-P4-006 to FR-P4-008 |
| `IDetectionEngine` | `ThreatDetectionEngine` | 5 | FR-P5-001 to FR-P5-009 |
| `IAlertRepository` | `SqliteAlertRepository` | 6 | FR-P6-001 to FR-P6-010 |
| `IQuarantineManager` | `QuarantineManager` | 7 | FR-P7-001 to FR-P7-008 |
| `IReportGenerator` | `ReportingService` | 8 | FR-P8-001 to FR-P8-003 |
| `IReputationProvider` | Optional provider adapter | 8 (optional) | NFR-004, PC-06 |

`MalwareScannerEngine` implements `IFileScanner` and internally delegates byte-level
detection to the engine adapter selected in Phase 3. The public contract stays
engine-agnostic.

---

## 2. Common result semantics

Every security-sensitive operation returns `OperationResult[T]`:

```python
@dataclass(frozen=True)
class OperationError:
    code: str
    message: str
    detail: str | None = None
    retryable: bool = False

@dataclass(frozen=True)
class OperationResult[T]:
    value: T | None = None
    error: OperationError | None = None
```

Rules:

1. `ok` means `error is None`. A successful operation may carry `None`.
2. A result may not carry both `value` and `error`; construction rejects it.
3. `unwrap()` raises `OperationFailure` with the original error.
4. Expected failures **never** raise; unexpected programmer errors do.
5. The UI must render the error state from the result and must not substitute fabricated
   data (GDR-002, GDR-003).

### Error code registry

Codes are stable identifiers for UI mapping, tests, and logs. New codes are additive.

| Code | Meaning | Typical retry |
|---|---|---|
| `invalid_target` | Target path, format, or argument rejected | No |
| `not_found` | Entity or record does not exist | No |
| `permission_denied` | OS permission or privilege boundary refused the operation | No |
| `io_error` | Filesystem or database I/O failure | Sometimes |
| `engine_unavailable` | Detection engine or signature database unavailable | Yes |
| `unsupported_format` | Parser/engine does not support the input | No |
| `parse_error` | Fatal parser failure; per-record errors are in `ParseOutcome` | No |
| `collection_error` | Collector could not read a source | Sometimes |
| `db_error` | Persistence failure; transaction rolled back | Sometimes |
| `integrity_mismatch` | Hash changed or identity check failed | No |
| `destination_conflict` | Restore target exists and overwrite was not approved | No |
| `not_confirmed` | User confirmation missing for quarantine/restore | No |
| `not_eligible` | File fails documented quarantine eligibility | No |
| `cancelled` | Cooperative cancellation completed | N/A |
| `validation_error` | Rule, setting, or filter failed validation | No |
| `untrusted_update` | Update signature/authenticity verification failed | No |
| `internal_error` | Unexpected failure; correlation ID logged | No |

`OperationCancelled` (an exception) is converted by the service boundary into a
`cancelled` result or a cancelled status, depending on the operation.

---

## 3. `IFileScanner`

```python
def engine_name() -> str
def health() -> ComponentHealth
def scan(
    target: ScanTarget,
    options: ScanOptions | None = None,
    *,
    progress: ProgressCallback | None = None,
    cancellation: CancellationToken | None = None,
) -> OperationResult[ScanReport]
def inspect(file: FileMetadata) -> OperationResult[FileMetadata]
```

**Invariants**

- Streams SHA-256; never loads whole files into memory.
- Applies exclusions and does not follow symlinks unless explicitly enabled.
- Emits `ProgressUpdate` with discovered/processed counts and current target.
- Each `FileScanFinding` uses exactly one `FileVerdict`; `SCAN_ERROR` requires `error`.
- `KNOWN_MALICIOUS`/`SUSPICIOUS` require `detection_source`.
- A cancelled run persists status `CANCELLED`; it cannot be reported as clean.
- Permission errors are findings/errors, not silent skips.

`ScanReport` contains the persisted `ScanResult` summary and per-file findings.

---

## 4. `IEventCollector`

```python
def collector_name() -> str
def health() -> ComponentHealth
def collect(
    query: EventCollectionQuery,
    *,
    cancellation: CancellationToken | None = None,
) -> OperationResult[EventBatch]
```

**Invariants**

- One adapter per platform; the Linux adapter is the only Phase 4 implementation.
- Every event carries provenance in reserved `metadata` keys:
  `source_platform`, `source_name`, `collected_at`, `collection_status`.
- `LogEvent.raw_data` preserves the original record when permitted.
- Unreadable/unsupported sources return a failure or `PARTIAL` status; they never return
  an empty successful batch that would look like "no incidents".
- `health()` exposes last success, errors, and missing permissions.

---

## 5. `ILogParser`

```python
def parser_id() -> str
def supported_formats() -> tuple[str, ...]
def parse(
    request: ParseRequest,
    *,
    cancellation: CancellationToken | None = None,
) -> OperationResult[ParseOutcome]
```

**Invariants**

- Only explicitly approved formats are accepted; others return `unsupported_format`.
- Malformed records are skipped with `ParserError(record_index, message, raw_record)` and
  do not abort the rest of the file.
- Input size and individual record size are bounded before allocation.
- `ParseOutcome` reports total, parsed, rejected, skipped, and errors accurately.
- Raw records are preserved where privacy policy permits; no silent normalisation loss.

---

## 6. `IDetectionEngine`

```python
def engine_name() -> str
def validate_rule(rule: DetectionRule) -> OperationResult[None]
def evaluate(
    events: Sequence[LogEvent],
    rules: Sequence[DetectionRule],
) -> OperationResult[tuple[DetectionFinding, ...]]
def test_rule(
    rule: DetectionRule,
    events: Sequence[LogEvent],
) -> OperationResult[tuple[DetectionFinding, ...]]
```

**Invariants**

- Deterministic for the same events/rules.
- Only enabled, valid rules run.
- Each finding has rule ID/name, matched event IDs, detection time, severity, evidence,
  explanation, and exactly one provenance class.
- `COLLECTION_ERROR` and `INCONCLUSIVE` are not presented as malicious detections.
- Duplicate suppression is defined and leaves original events intact.
- No Qt/UI imports (enforced).

---

## 7. `IAlertRepository`

```python
def add(alert) -> OperationResult[SecurityAlert]
def get(alert_id) -> OperationResult[SecurityAlert | None]
def update(alert) -> OperationResult[SecurityAlert]
def change_status(alert_id, new_status, *, changed_at, changed_by="local-user", note=None)
def search(filters, page) -> OperationResult[Page[SecurityAlert]]
def link_events(alert_id, event_ids) -> OperationResult[None]
def events_for(alert_id) -> OperationResult[tuple[LogEvent, ...]]
def status_history(alert_id) -> OperationResult[tuple[AlertStatusChange, ...]]
```

**Invariants**

- Status changes append an audit record; history is never overwritten.
- Filters compose with AND semantics; empty tuples mean "no constraint".
- Search returns a stable order (newest first) and an accurate total.
- Linking events is idempotent; unknown IDs fail the transaction.
- Evidence is returned verbatim, not regenerated.

Phase 2 adds sibling repository protocols for events, scans, files, rules,
investigations, quarantine, audit, and settings using the same style.

---

## 8. `IQuarantineManager`

```python
def assess(file) -> OperationResult[QuarantineEligibility]
def quarantine(request) -> OperationResult[QuarantineRecord]
def restore(request) -> OperationResult[QuarantineRecord]
def verify(record_id) -> OperationResult[IntegrityCheck]
def list_records(page, *, status=None) -> OperationResult[Page[QuarantineRecord]]
```

**Invariants**

- Unconfirmed requests return `not_confirmed`.
- Eligibility is documented and checked before isolation.
- File identity and SHA-256 are verified before and after the move.
- Storage paths are application-controlled, collision-resistant, and never overwritten.
- Partial failures are reported as failures; the record reflects the real status.
- Restoration requires a second confirmation and handles destination conflicts.
- No privileged command is assembled or executed in the UI layer.

---

## 9. `IReportGenerator`

```python
def supported_formats() -> tuple[ReportFormat, ...]
def generate(spec) -> OperationResult[ReportArtifact]
```

**Invariants**

- Only persisted records are exported; no sample or placeholder rows.
- `supported_formats()` reflects real capability; CSV and JSON first, PDF only if
  implemented.
- Destination validation happens before writing.
- Failed exports do not leave a truncated file presented as complete.

---

## 10. `IReputationProvider`

```python
def provider_name() -> str
def is_enabled() -> bool
def lookup(sha256, *, cancellation=None) -> OperationResult[ReputationResult]
```

**Invariants**

- Disabled by default; never called implicitly.
- Sends only the hash, never file contents.
- Provider failure is `UNKNOWN`/error, not `CLEAN`.
- The selected provider is an open decision; no provider is approved in Phase 0.

---

## 11. Domain entities

Defined in `src/cerberus/domain/entities.py` with the FR-P2-003 fields plus narrowly
justified extensions:

| Entity | Required fields | Phase-0 extensions |
|---|---|---|
| `LogEvent` | id, timestamp, source, category, event_type, severity, message, raw_data, host, metadata | - |
| `SecurityAlert` | id, title, description, severity, detection_source, detection_type, status, created_at, updated_at, evidence, related_event_ids, related_scan_id | - |
| `ScanResult` | id, target_path, scan_type, started_at, completed_at, status, files_scanned, threats_detected, errors_count, summary | - |
| `FileMetadata` | id, file_path, file_name, file_size, extension, modified_at, created_at, sha256, scan_status | `scan_id`, `detection_name`, `detection_source`, `error_detail` (needed by FR-P3-005/006 and the scan-file relationship) |
| `DetectionRule` | id, name, description, rule_type, severity, enabled, definition, created_at, updated_at | `version` (needed by FR-P5-002) |
| `Investigation` | id, title, description, status, created_at, updated_at | - |
| `QuarantineRecord` | id, original_path, stored_path, sha256, original_permissions, quarantine_time, status, related_alert_id | - |

All entities are frozen dataclasses with validation. IDs are UUIDv4 strings; times are
timezone-aware. `DetectionRule.definition` is an opaque JSON object until Phase 5.

### Classification vocabulary

`FileVerdict`, `FindingProvenance`, and `AlertStatus` exactly mirror FR-P3-006, FR-P5-005,
and FR-P6-005. `tests/unit/test_entities.py` asserts the value sets so a later refactor
cannot silently drop or rename a mandated class.

---

## 12. Contract testing

- `tests/unit/test_contracts.py` proves that an implementation of each interface is
  accepted by `isinstance(..., Protocol)` and that result semantics are correct.
- `tests/unit/test_types.py` exercises DTO invariants.
- The fakes are test doubles only. They are never wired into the application and never
  shown to a user.
- Phase-specific implementations must add conformance tests; changing a protocol method
  is a breaking change and requires updating this document.
