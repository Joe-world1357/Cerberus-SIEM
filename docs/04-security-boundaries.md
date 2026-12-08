# 04 - Security Boundaries and Threat Model

**Phase:** 0 (FR-P0-005, GDR-009, NFR-003)
**Status:** Boundary design accepted; the quarantine privilege mechanism remains an open
decision (ADR-015) to be resolved before Phase 7.

This document defines what is trusted, what is not, which operations require elevation,
and how those operations are isolated. It does not implement the controls; each owning
phase must implement and test them.

---

## 1. Scope and assumptions

- Cerberus runs on a single Linux host under a normal user account.
- The host OS, its package manager, and the user's login session are trusted.
- Files being scanned, imported logs, rule files, and network responses are **untrusted**.
- The local user is trusted to see their own data, but the application must not let a
  malicious file or log content escalate privileges or execute code.
- Windows support is deferred (ADR-008). The boundaries below are written so a Windows
  adapter can be added without moving security logic into the UI.

---

## 2. Assets

| Asset | Why it matters | Primary control |
|---|---|---|
| SQLite database | Paths, hashes, events, alert evidence, investigations | File mode `0600`, local-only, repository boundary |
| Quarantine store | Potentially malicious files | `0700` directory, `0600` files, no execution, integrity hashes |
| Detection rules | Drive alerts and response | Validated declarative format, no code execution |
| Audit trail | Accountability and investigation | Append-only status history and `audit_log` |
| Application logs | Diagnosis without leaking sensitive data | Structured logging + redaction |
| Optional credentials | Reputation/update access | OS keyring, never embedded or logged |
| Update artifacts | Supply-chain integrity | Signature verification before installation |

---

## 3. Trust boundaries

```mermaid
flowchart LR
    U["Local user"] -->|"explicit actions"| UI["UI process\n(unprivileged)"]
    UI -->|"typed service calls"| SVC["Business logic\n(unprivileged)"]
    SVC -->|"repository protocol"| DB[("SQLite\n0600")]
    SVC -->|"collector / parser interface"| FILE["Filesystem and logs\n(untrusted content)"]
    SVC -->|"fixed verbs + structured args"| HELPER["Privileged helper\n(Phase 7, least privilege)"]
    HELPER -->|"isolated move/restore"| Q[("Quarantine\n0700")]
    SVC -.->|"optional, user-enabled"| NET["Reputation / update endpoint"]
```

Boundary rules:

1. The UI never opens the database, never calls `subprocess`, and never performs privileged
   filesystem operations.
2. Untrusted content crosses into the application only through a parser, collector, or
   scanner that validates size, encoding, and structure.
3. The privileged helper is the only component that may perform operations the user
   cannot perform directly. It has no UI code, no database access, and no network access.
4. Optional network integrations are outbound-only and disabled by default.

---

## 4. Operations requiring elevation

| Operation | Why it may need elevation | Isolation |
|---|---|---|
| Read `systemd` journal | User may not be in `systemd-journal` group | Read-only collector adapter; report missing permission as health status |
| Read `/var/log/*` | Some files are root-only | Collector adapter with explicit allowlist; report denial |
| Quarantine a file outside the user's writable area | Move/delete from protected path | Phase 7 privileged helper |
| Restore to a protected destination | Write to protected path | Phase 7 privileged helper |
| Install a system-wide update | Write to system locations | Phase 8 approved update mechanism; otherwise user-local install |
| Windows Event Log (deferred) | Security log access often requires elevation | Future Windows collector adapter; not implemented |

**Least privilege:** reading logs must not require root if group membership suffices.
Quarantine of user-owned files must not invoke the helper at all. Elevation is requested
per operation, not for the whole application.

---

## 5. Privileged helper model (Phase 7 gate)

The exact mechanism (`pkexec`/Polkit vs a setuid helper) is **not decided**. Any chosen
mechanism must satisfy:

1. **Fixed verb set** - for example `quarantine`, `restore`, `verify` - never a free-form
   command or shell string.
2. **Structured arguments** - canonical absolute paths, expected SHA-256, operation ID;
   no shell metacharacters are interpreted.
3. **Caller authorization** - the desktop session user is authenticated; the helper
   refuses other users.
4. **No network, no UI, no database** - the helper reads/writes only the quarantine store
   and the specific target.
5. **Minimal environment** - no inherited `LD_*`, `PATH` assumptions, or user-controlled
   config.
6. **Audit** - every invocation is logged with operation ID, target hash, and result.
7. **Timeouts and size limits** - no unbounded reads.
8. **Fail closed** - ambiguous identity or hash mismatch aborts; success is never assumed.
9. **No execution** - quarantined files are never opened for execution or interpreted.
10. **Packaging integrity** - the helper binary is installed root-owned and not writable
    by the user.

The helper protocol, packaging, and tests are Phase 7 deliverables. Phase 0 only fixes
the boundary and the non-negotiable properties.

---

## 6. Filesystem safety rules

These rules apply to the scanner, quarantine manager, report exporter, and any future
file operation.

### Path handling

- Reject empty paths, NUL bytes, and paths longer than the platform limit.
- Canonicalize with `Path.resolve(strict=True)` before use; re-check containment where a
  directory boundary is intended.
- Do not construct paths by string concatenation of user input; use `Path` joins and
  validate the final resolved path.
- Do not follow symlinks by default. Directory walks use
  `os.scandir(..., follow_symlinks=False)` or equivalent; file opens use `O_NOFOLLOW`
  where supported.
- Reject device files, sockets, and FIFOs during scanning; report them as skipped, not
  clean.

### TOCTOU and identity

- Open the file once, `fstat` the descriptor, hash from that descriptor, and compare the
  pre/post size and modification time.
- Before quarantine, verify the file's SHA-256 and identity. After the move, verify the
  stored object again (FR-P7-004).
- Treat any mismatch as `integrity_mismatch` and abort.
- Do not use a path as proof of identity after a rename.

### Writes and overwrite protection

- Create new files with `O_CREAT | O_EXCL` and mode `0600`.
- Quarantine storage names are UUIDv4-based and collision-checked; never reuse a name.
- Same-filesystem moves use atomic `os.replace`; cross-filesystem moves copy, `fsync`,
  verify the hash, then unlink the source. A failure leaves the original intact and the
  operation marked failed.
- Report destination conflicts (`destination_conflict`) instead of overwriting unless the
  user explicitly approved overwrite for a restore.

### Quarantine store

- Location: `$XDG_DATA_HOME/cerberus/quarantine/` (or the privileged store when
  elevation is required).
- Directory mode `0700`; file mode `0600`; no execute bit; no world access.
- Store only the isolated object and the database record; do not store executable
  wrappers or metadata that would let the file be invoked.
- Restoration removes the stored object only after the destination write and hash
  verification succeed.

---

## 7. Input validation

| Input | Validation |
|---|---|
| Scan target | Exists, regular file/directory, readable; symlink policy applied |
| Exclusions | Non-empty patterns, bounded count/length, applied after canonicalization |
| File size | Configurable maximum; hashing streams in fixed-size chunks |
| Imported logs | Approved format, maximum file size, encoding allowlist, maximum record and line length, bounded field count |
| Parser records | Strict field validation; malformed records rejected with index and reason |
| Detection rules | Validated schema (Phase 5), size limit, no executable code, version check |
| Search and filters | Typed values, bounded text length, parameterized queries, escaped LIKE wildcards |
| Report destination | Absolute path, writable, not inside the quarantine store, no overwrite by default |
| Restore destination | Absolute path, conflict check, no traversal outside the selected directory |
| Settings | Type/range checks before persistence; unknown keys rejected |
| JSON evidence | Parsed as an object, size-limited, rendered as text in the UI (never HTML/script) |

All validation failures return `validation_error` or a more specific code. They are
logged at WARNING without echoing the full malicious payload.

---

## 8. Process execution

Only `cerberus.integrations` may import `subprocess` (enforced by the architecture test).
When a subprocess is required (for example the approved detection engine CLI or the
Phase 7 helper):

```python
subprocess.run(
    [absolute_binary, "--fixed-flag", validated_value],
    shell=False,
    check=False,
    timeout=30,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    env=minimal_environment,
    cwd="/",
)
```

Rules:

- Never `shell=True`, never `os.system`, never `eval`/`exec` on untrusted data.
- Binary paths come from an allowlist, not from user input or `PATH` lookup alone.
- Bound captured output; truncate and record that truncation occurred.
- Treat non-zero exits and timeouts as explicit errors; timeout is not "clean".
- Do not pass untrusted strings as command flags; use fixed verbs and positional values.
- Sanitize the environment (`PATH` fixed, no `LD_PRELOAD`, no proxy variables unless
  explicitly configured).

---

## 9. Secrets, privacy, and network

- No credentials, API keys, or signing keys are embedded in source or packaging.
- Optional provider credentials live in the OS keyring, never in SQLite or logs.
- Online reputation is **disabled by default** and only sends a SHA-256 hash, never file
  contents (NFR-004).
- No telemetry, analytics, or crash upload is enabled by default.
- Update metadata and artifacts are fetched over HTTPS and verified before installation
  (Phase 8).
- The application remains fully functional offline; network failure cannot produce a
  false "clean" result.

---

## 10. Logging and audit

- Logs are structured JSON lines with timestamp, level, component, operation, and error
  details (FR-P2-006).
- A redaction filter removes credentials, raw file contents, full raw log payloads, and
  full quarantine paths at INFO.
- Audit-worthy actions are written to `audit_log` and `alert_status_history`, not only to
  the application log.
- Log files are `0600` in the user's state directory and rotated.
- UI error messages include a correlation ID, not a stack trace or sensitive path.

---

## 11. Updates (Phase 8)

Before any update code is written, the project must approve:

- A distribution channel and signing key ownership.
- A signed manifest format containing version, hashes, and compatibility.
- Signature verification with a pinned public key, before extraction or installation.
- Atomic installation and rollback to the previous version on failure.
- No execution of untrusted scripts; package installation uses the OS package manager or
  a verified artifact with a fixed procedure.

Unsigned or unverifiable updates are rejected with `untrusted_update`.

---

## 12. Dependency and build security

- Pin direct dependencies and commit a lock file; review transitive changes.
- Run `pip-audit` (or equivalent) in CI and before release.
- Do not install packages at runtime.
- Build in a clean environment; do not ship development tools or test fixtures.
- Qt/PySide6 LGPL obligations are reviewed before distribution.
- The prototype's cloud credentials and Docker stack are not part of Cerberus (C-01,
  C-05).

---

## 13. Security test requirements

Each phase adds tests for its boundary:

| Phase | Security tests |
|---|---|
| 2 | SQL injection attempts through filters; DB file permissions; migration failure rollback |
| 3 | Symlink escape, permission-denied files, huge files, hash mismatch, cancellation, "error never clean" |
| 4 | Malformed/oversized logs, encoding attacks, path traversal in import, missing permissions, partial collection |
| 5 | Malicious rule definitions, ReDoS-style patterns, rule size limits, provenance separation |
| 6 | Filter/search injection, evidence rendering as text, audit immutability |
| 7 | Confirmation bypass, TOCTOU, overwrite attempts, destination traversal, helper argument injection, failed-move recovery |
| 8 | Report path traversal, CSV formula injection, update signature failure, settings tampering |

CSV exports must neutralise spreadsheet formula injection (`=`, `+`, `-`, `@` prefixes)
for text fields.

---

## 14. Residual risks and limitations

1. **No encryption at rest in the initial release.** A local process with the same user
   can read the database. OS permissions are the only control. This must be disclosed.
2. **A privileged helper increases attack surface.** Its verb set and argument validation
   must be minimal and heavily tested.
3. **Detection is not guaranteed.** The SRS explicitly says acceptance does not establish
   comprehensive antivirus effectiveness. ClamAV/other engines have signature and
   evasion limits.
4. **Log evidence can be incomplete or attacker-controlled.** Provenance and collection
   status are shown; absence of evidence is not proof of safety.
5. **Qt and third-party CVEs** require a patch/update process.
6. **The Linux-first deviation** leaves Windows-specific threats and event sources
   unimplemented until the scope is revisited.
7. **Local denial of service** (for example a very large file or log) is bounded by size
   limits and cancellation, but not eliminated.
