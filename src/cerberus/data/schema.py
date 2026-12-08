"""Embedded copy of the authoritative initial schema (FR-P2-002).

The reference DDL lives in ``docs/schema/0001_initial.sql``. This module embeds the same
text so migrations work from an installed package, and a parity test asserts the two stay
identical. The Alembic migration uses this script; ``alembic_version`` is managed by
Alembic itself and is therefore filtered out when applying.
"""

from __future__ import annotations

INITIAL_SCHEMA_SQL = """\
-- Cerberus initial schema - reference DDL (Phase 0 deliverable, FR-P0-004).
--
-- Phase 2 implements this as an Alembic migration. Until then this file is the
-- authoritative schema specification and is validated by tests/unit/test_schema.py.
--
-- Conventions
--   * IDs are canonical UUIDv4 strings.
--   * Timestamps are ISO-8601 UTC text, e.g. 2026-12-07T09:30:00.000Z.
--   * JSON columns are TEXT containing a JSON object, enforced by json_valid().
--   * Foreign keys must be enabled per connection: PRAGMA foreign_keys = ON.
--   * Requires SQLite 3.38+ (STRICT tables, built-in JSON functions).
--
-- This file does not configure journal mode or other connection pragmas; those are
-- the responsibility of the Phase 2 connection factory.

CREATE TABLE scan_results (
    id                TEXT    PRIMARY KEY,
    target_path       TEXT    NOT NULL,
    scan_type         TEXT    NOT NULL CHECK (scan_type IN ('file', 'folder')),
    started_at        TEXT    NOT NULL,
    completed_at      TEXT,
    status            TEXT    NOT NULL CHECK (
                          status IN ('pending', 'running', 'completed', 'failed', 'cancelled')
                      ),
    files_scanned     INTEGER NOT NULL DEFAULT 0 CHECK (files_scanned >= 0),
    threats_detected  INTEGER NOT NULL DEFAULT 0 CHECK (threats_detected >= 0),
    errors_count      INTEGER NOT NULL DEFAULT 0 CHECK (errors_count >= 0),
    summary           TEXT,
    created_at        TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (completed_at IS NULL OR completed_at >= started_at)
) STRICT;

CREATE TABLE file_metadata (
    id                TEXT    PRIMARY KEY,
    scan_id           TEXT    REFERENCES scan_results (id) ON DELETE CASCADE,
    file_path         TEXT    NOT NULL,
    file_name         TEXT    NOT NULL,
    file_size         INTEGER NOT NULL CHECK (file_size >= 0),
    extension         TEXT    NOT NULL DEFAULT '',
    modified_at       TEXT,
    created_at        TEXT,
    sha256            TEXT    CHECK (
                          sha256 IS NULL
                          OR (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*')
                      ),
    scan_status       TEXT    NOT NULL CHECK (
                          scan_status IN (
                              'known_malicious', 'suspicious', 'clean',
                              'inconclusive', 'scan_error', 'skipped'
                          )
                      ),
    detection_name    TEXT,
    detection_source  TEXT,
    error_detail      TEXT,
    UNIQUE (scan_id, file_path)
) STRICT;

CREATE TABLE log_events (
    id          TEXT PRIMARY KEY,
    timestamp   TEXT NOT NULL,
    source      TEXT NOT NULL,
    category    TEXT NOT NULL,
    event_type  TEXT NOT NULL,
    severity    TEXT NOT NULL CHECK (severity IN ('critical', 'high', 'medium', 'low', 'info')),
    message     TEXT NOT NULL,
    raw_data    TEXT,
    host        TEXT,
    metadata    TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metadata)),
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) STRICT;

CREATE TABLE security_alerts (
    id                TEXT PRIMARY KEY,
    title             TEXT NOT NULL,
    description       TEXT NOT NULL,
    severity          TEXT NOT NULL CHECK (severity IN ('critical', 'high', 'medium', 'low', 'info')),
    detection_source  TEXT NOT NULL,
    detection_type    TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'new' CHECK (
                          status IN ('new', 'under_investigation', 'resolved', 'false_positive')
                      ),
    created_at        TEXT NOT NULL,
    updated_at        TEXT NOT NULL,
    evidence          TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(evidence)),
    related_scan_id   TEXT REFERENCES scan_results (id) ON DELETE SET NULL,
    CHECK (updated_at >= created_at)
) STRICT;

CREATE TABLE alert_events (
    alert_id  TEXT NOT NULL REFERENCES security_alerts (id) ON DELETE CASCADE,
    event_id  TEXT NOT NULL REFERENCES log_events (id) ON DELETE CASCADE,
    linked_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    note      TEXT,
    PRIMARY KEY (alert_id, event_id)
) STRICT;

CREATE TABLE alert_files (
    alert_id  TEXT NOT NULL REFERENCES security_alerts (id) ON DELETE CASCADE,
    file_id   TEXT NOT NULL REFERENCES file_metadata (id) ON DELETE CASCADE,
    linked_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (alert_id, file_id)
) STRICT;

CREATE TABLE detection_rules (
    id          TEXT    PRIMARY KEY,
    name        TEXT    NOT NULL UNIQUE,
    description TEXT    NOT NULL,
    rule_type   TEXT    NOT NULL,
    severity    TEXT    NOT NULL CHECK (severity IN ('critical', 'high', 'medium', 'low', 'info')),
    enabled     INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    definition  TEXT    NOT NULL CHECK (json_valid(definition)),
    version     INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (updated_at >= created_at)
) STRICT;

CREATE TABLE investigations (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'closed')),
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (updated_at >= created_at)
) STRICT;

CREATE TABLE investigation_alerts (
    investigation_id TEXT NOT NULL REFERENCES investigations (id) ON DELETE CASCADE,
    alert_id         TEXT NOT NULL REFERENCES security_alerts (id) ON DELETE CASCADE,
    linked_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (investigation_id, alert_id)
) STRICT;

CREATE TABLE investigation_events (
    investigation_id TEXT NOT NULL REFERENCES investigations (id) ON DELETE CASCADE,
    event_id         TEXT NOT NULL REFERENCES log_events (id) ON DELETE CASCADE,
    linked_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (investigation_id, event_id)
) STRICT;

CREATE TABLE quarantine_records (
    id                   TEXT PRIMARY KEY,
    original_path        TEXT NOT NULL,
    stored_path          TEXT NOT NULL UNIQUE,
    sha256               TEXT NOT NULL CHECK (
                             length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'
                         ),
    original_permissions TEXT,
    quarantine_time      TEXT NOT NULL,
    status               TEXT NOT NULL CHECK (
                             status IN (
                                 'quarantined', 'restored',
                                 'restore_failed', 'quarantine_failed'
                             )
                         ),
    related_alert_id     TEXT REFERENCES security_alerts (id) ON DELETE SET NULL,
    restored_at          TEXT,
    error_detail         TEXT,
    CHECK (restored_at IS NULL OR restored_at >= quarantine_time)
) STRICT;

CREATE TABLE alert_status_history (
    id          TEXT PRIMARY KEY,
    alert_id    TEXT NOT NULL REFERENCES security_alerts (id) ON DELETE CASCADE,
    from_status TEXT CHECK (
                    from_status IS NULL
                    OR from_status IN ('new', 'under_investigation', 'resolved', 'false_positive')
                ),
    to_status   TEXT NOT NULL CHECK (
                    to_status IN ('new', 'under_investigation', 'resolved', 'false_positive')
                ),
    changed_at  TEXT NOT NULL,
    changed_by  TEXT NOT NULL,
    note        TEXT
) STRICT;

CREATE TABLE audit_log (
    id          TEXT PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_id   TEXT NOT NULL,
    action      TEXT NOT NULL,
    actor       TEXT NOT NULL,
    detail      TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(detail)),
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) STRICT;

CREATE TABLE app_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL CHECK (json_valid(value)),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) STRICT;

-- Managed by Alembic in Phase 2. Present here so schema parity can be verified.
CREATE TABLE alembic_version (
    version_num TEXT PRIMARY KEY
) STRICT;

CREATE INDEX idx_scan_results_target ON scan_results (target_path);
CREATE INDEX idx_scan_results_started ON scan_results (started_at);
CREATE INDEX idx_scan_results_status ON scan_results (status);

CREATE INDEX idx_file_metadata_scan ON file_metadata (scan_id);
CREATE INDEX idx_file_metadata_sha256 ON file_metadata (sha256);
CREATE INDEX idx_file_metadata_status ON file_metadata (scan_status);

CREATE INDEX idx_log_events_timestamp ON log_events (timestamp);
CREATE INDEX idx_log_events_source ON log_events (source);
CREATE INDEX idx_log_events_category_type ON log_events (category, event_type);
CREATE INDEX idx_log_events_severity ON log_events (severity);

CREATE INDEX idx_alerts_status ON security_alerts (status);
CREATE INDEX idx_alerts_severity ON security_alerts (severity);
CREATE INDEX idx_alerts_created_at ON security_alerts (created_at);
CREATE INDEX idx_alerts_detection_source ON security_alerts (detection_source);
CREATE INDEX idx_alerts_scan ON security_alerts (related_scan_id);

CREATE INDEX idx_alert_events_event ON alert_events (event_id);
CREATE INDEX idx_alert_files_file ON alert_files (file_id);
CREATE INDEX idx_investigation_alerts_alert ON investigation_alerts (alert_id);
CREATE INDEX idx_investigation_events_event ON investigation_events (event_id);
CREATE INDEX idx_alert_status_history_alert ON alert_status_history (alert_id, changed_at);

CREATE INDEX idx_quarantine_sha256 ON quarantine_records (sha256);
CREATE INDEX idx_quarantine_status ON quarantine_records (status);
CREATE INDEX idx_quarantine_alert ON quarantine_records (related_alert_id);

CREATE INDEX idx_audit_log_entity ON audit_log (entity_type, entity_id, recorded_at);
"""

#: Statements that Alembic owns and that must not be executed by the migration.
ALEMBIC_MANAGED_STATEMENTS = ("CREATE TABLE alembic_version",)

#: Tables in dependency order; downgrade drops them in reverse.
SCHEMA_TABLES: tuple[str, ...] = (
    "scan_results",
    "file_metadata",
    "log_events",
    "security_alerts",
    "alert_events",
    "alert_files",
    "detection_rules",
    "investigations",
    "investigation_alerts",
    "investigation_events",
    "quarantine_records",
    "alert_status_history",
    "audit_log",
    "app_settings",
)


def split_sql_statements(sql: str) -> list[str]:
    """Split a SQL script into individual statements.

    The reference schema contains no semicolons inside string literals, so a simple
    scanner is sufficient and predictable. ``--`` comments are removed.
    """
    statements: list[str] = []
    buffer: list[str] = []
    for raw_line in sql.splitlines():
        line = raw_line.split("--", 1)[0]
        if not line.strip():
            continue
        buffer.append(line)
        if line.rstrip().endswith(";"):
            statement = "\n".join(buffer).strip().rstrip(";").strip()
            if statement:
                statements.append(statement)
            buffer = []
    trailing = "\n".join(buffer).strip()
    if trailing:
        statements.append(trailing)
    return statements


def migration_statements() -> list[str]:
    """Return the statements a migration must run (without Alembic's own table)."""
    statements: list[str] = []
    for statement in split_sql_statements(INITIAL_SCHEMA_SQL):
        if statement.startswith(ALEMBIC_MANAGED_STATEMENTS):
            continue
        statements.append(statement)
    return statements
