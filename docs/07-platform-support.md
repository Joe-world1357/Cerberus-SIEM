# 07 - Platform Support and Capability Matrix

**Phase:** 0 (FR-P0-002, GDR-008)
**Status:** Linux baseline approved. Windows support deferred by ADR-008. The product
must not claim Windows support until a Windows adapter and release testing exist.

---

## 1. Supported platform (current milestone)

| Item | Supported |
|---|---|
| OS | Ubuntu 22.04 LTS, Ubuntu 24.04 LTS |
| Architecture | x86_64 |
| Display | X11 and Wayland (Qt 6 native; XWayland fallback) |
| Runtime | Bundled Python 3.12/3.13 by PyInstaller |
| Database | SQLite 3.38+ (bundled with the runtime) |
| Data locations | XDG base directories (ADR-007) |
| Packaging | PyInstaller `onedir` + AppImage (Phase 8); `.deb` optional |

Other modern Linux distributions (Debian 12, Fedora 40+) are **best effort**, not a
supported contract. A distribution is supported only after the Phase 8 packaging and
smoke tests pass on it.

### Linux prerequisites

- A graphical session (X11 or Wayland). Headless servers are not a supported desktop
  target.
- Permission to read the selected scan targets and log sources.
- `systemd-journal` group membership if journal collection is approved in Phase 4.
- No root privileges for normal operation. Elevation, when required, is per operation
  through the Phase 7 helper.

---

## 2. Capability matrix

| Capability | Linux (current) | Windows (deferred) |
|---|---|---|
| File/folder scanning | Planned Phase 3 | Same contract; adapter needed |
| SHA-256 streaming | Cross-platform | Cross-platform |
| POSIX permissions capture | Yes (`stat` mode) | Alternative ACL model needed |
| Event collection | Phase 4: journald and/or syslog (open decision) | Windows Event Log adapter absent |
| Host/user normalization | Phase 4 | Absent |
| Quarantine | Phase 7: user dir + privileged helper | Privilege model differs |
| Notifications | Qt system tray / desktop notification (Phase 1) | Qt equivalent |
| Packaging | AppImage/deb | MSI/NSIS absent |
| Update verification | Phase 8, provider open | Same mechanism once approved |

---

## 3. Linux-specific design notes

### Event sources (open until Phase 4)

The SRS allows `systemd` journal or configured syslog files, subject to Phase 0/4
validation. No source is selected yet. The Phase 4 gate must approve:

- Whether journald, syslog files, or both are in scope.
- The exact channels/files and the fields collected.
- Required group membership and behaviour when permission is missing.
- Rotation/cursor handling and duplicate prevention.

The collector must report "permission missing" and "source unsupported" explicitly
(FR-P4-010). It must not return an empty successful batch that looks like a quiet host.

### Filesystem

- Symlinks are not followed by default; the scanner reports them as skipped or rejects
  them according to policy.
- POSIX mode bits, owner, group, mtime, and ctime are captured for evidence.
- Quarantine uses `0700` directories and `0600` files.
- Cross-filesystem moves are copy + fsync + verify + unlink, never a blind rename.

### Desktop integration

- Qt platform plugins for `xcb` and `wayland` are bundled.
- The application must start with `QT_QPA_PLATFORM=offscreen` in tests and CI.
- File dialogs use the native Qt dialog; no shell commands to open files.
- No autostart, no background daemon, no kernel module in the initial release.

### Packaging

- AppImage is the primary portable artifact.
- A `.deb` may be produced if system integration or desktop entries are required.
- The bundle includes the Qt plugins, SQLite, and the detection-engine adapter (Phase 3/8).
- The update mechanism must verify signatures before replacing the bundle (Phase 8).

---

## 4. Windows deferral plan

**Current status:** no Windows code, no Windows installer, no Windows testing. The SRS
Windows requirements remain unmet. This is visible in the Phase 0 report and must be
raised at release review.

**What is already neutral**

- `IEventCollector` isolates collection.
- The privileged helper boundary is platform-neutral.
- Domain entities use portable primitives (UTC, UUID, UTF-8 paths).
- Path handling uses `pathlib`, not hard-coded separators.
- No Linux API is imported outside `integrations/linux/`.

**What a future Windows phase must add**

1. `integrations/windows/` with an Event Log collector (`pywin32` or `wevtutil` behind
   the adapter, approved before implementation).
2. Windows path and ACL handling for quarantine eligibility and restoration.
3. A Windows privilege model (UAC/elevated helper) satisfying the Phase 7 helper rules.
4. MSI/NSIS packaging and code-signing.
5. A Windows CI runner and release tests.

**Rules for current code**

- Do not add `os.name == "nt"` branches outside `integrations/`.
- Do not assume POSIX permissions in domain logic; treat them as optional metadata.
- Do not use `/tmp`, `/var/log`, or `/home` literals outside tests and Linux adapters.
- Keep file paths as `str`/`Path` passed through the contracts; do not embed separators.

---

## 5. Testing matrix

| Test | Ubuntu 22.04 | Ubuntu 24.04 | Windows |
|---|---|---|---|
| Unit + contracts | Required | Required | N/A now |
| Integration (SQLite) | Required | Required | N/A now |
| GUI offscreen | Required | Required | N/A now |
| Real display smoke | Manual per release | Manual per release | N/A now |
| Packaging install/launch | Phase 8 | Phase 8 | N/A now |
| Event collector | Phase 4 | Phase 4 | Deferred |

---

## 6. Known platform limitations

1. **Windows is not supported in this milestone.** This is an approved deviation, not a
   satisfied requirement.
2. **journald field availability** varies by distribution and service configuration; the
   collector must degrade explicitly.
3. **Wayland** restricts some global shortcuts and window-control behavior; the UI must
   not depend on X11-only APIs.
4. **AppImage sandboxing** varies by distribution (for example Ubuntu 24.04 AppArmor
   restrictions); the Phase 8 packaging test must verify launch, not assume it.
5. **No at-rest encryption**; the database and quarantine rely on POSIX permissions.
6. **Privilege escalation** mechanism and packaging are not chosen until Phase 7.
