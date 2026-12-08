"""Validate the Phase 0 reference schema against real SQLite.

This is not the Phase 2 migration implementation. It proves the published DDL is
syntactically valid and that its integrity rules actually reject bad data.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "docs" / "schema" / "0001_initial.sql"
NOW = "2026-12-07T09:30:00.000Z"
LATER = "2026-12-07T09:35:00.000Z"
SHA = "c" * 64

EXPECTED_TABLES = {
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
    "alembic_version",
}


def uid() -> str:
    return str(uuid4())


@pytest.fixture
def conn() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    yield connection
    connection.close()


def insert_scan(conn: sqlite3.Connection, scan_id: str | None = None) -> str:
    scan_id = scan_id or uid()
    conn.execute(
        """
        INSERT INTO scan_results (id, target_path, scan_type, started_at, status)
        VALUES (?, ?, ?, ?, ?)
        """,
        (scan_id, "/home/user/samples", "folder", NOW, "running"),
    )
    return scan_id


def insert_file(
    conn: sqlite3.Connection,
    scan_id: str | None,
    *,
    file_id: str | None = None,
    path: str = "/home/user/samples/a.bin",
    sha256: str = SHA,
    status: str = "clean",
) -> str:
    file_id = file_id or uid()
    conn.execute(
        """
        INSERT INTO file_metadata
            (id, scan_id, file_path, file_name, file_size, extension, sha256, scan_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (file_id, scan_id, path, Path(path).name, 10, Path(path).suffix, sha256, status),
    )
    return file_id


def insert_event(conn: sqlite3.Connection) -> str:
    event_id = uid()
    conn.execute(
        """
        INSERT INTO log_events
            (id, timestamp, source, category, event_type, severity, message)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (event_id, NOW, "journald", "authentication", "login_failed", "medium", "failed login"),
    )
    return event_id


def insert_alert(conn: sqlite3.Connection) -> str:
    alert_id = uid()
    conn.execute(
        """
        INSERT INTO security_alerts
            (id, title, description, severity, detection_source, detection_type,
             created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (alert_id, "Brute force", "Repeated failures", "high",
         "threat-detection-engine", "brute_force", NOW, NOW),
    )
    return alert_id


def test_schema_creates_all_tables_and_indexes(conn: sqlite3.Connection) -> None:
    tables = {
        row["name"]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert tables >= EXPECTED_TABLES

    indexes = {
        row["name"]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
    }
    assert "idx_log_events_timestamp" in indexes
    assert "idx_alerts_status" in indexes
    assert "idx_file_metadata_sha256" in indexes
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_foreign_keys_are_enforced(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        insert_file(conn, scan_id=uid())


def test_check_constraints_reject_bad_records(conn: sqlite3.Connection) -> None:
    scan_id = insert_scan(conn)

    with pytest.raises(sqlite3.IntegrityError):
        insert_file(conn, scan_id, status="clean_is_not_a_verdict")

    with pytest.raises(sqlite3.IntegrityError):
        insert_file(conn, scan_id, sha256="too-short")

    with pytest.raises(sqlite3.IntegrityError):
        insert_file(conn, scan_id, sha256="D" * 64)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO log_events
                (id, timestamp, source, category, event_type, severity, message)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (uid(), NOW, "journald", "auth", "login_failed", "catastrophic", "x"),
        )

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO log_events
                (id, timestamp, source, category, event_type, severity, message, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (uid(), NOW, "journald", "auth", "login_failed", "low", "x", "not-json"),
        )


def test_scan_file_uniqueness_and_cascade(conn: sqlite3.Connection) -> None:
    scan_id = insert_scan(conn)
    insert_file(conn, scan_id, path="/home/user/samples/a.bin")

    with pytest.raises(sqlite3.IntegrityError):
        insert_file(conn, scan_id, path="/home/user/samples/a.bin")

    conn.execute("DELETE FROM scan_results WHERE id = ?", (scan_id,))
    remaining = conn.execute("SELECT COUNT(*) AS n FROM file_metadata").fetchone()["n"]
    assert remaining == 0


def test_alert_event_and_investigation_relationships(conn: sqlite3.Connection) -> None:
    scan_id = insert_scan(conn)
    file_id = insert_file(conn, scan_id)
    event_id = insert_event(conn)
    alert_id = insert_alert(conn)

    conn.execute(
        "INSERT INTO alert_events (alert_id, event_id, linked_at) VALUES (?, ?, ?)",
        (alert_id, event_id, NOW),
    )
    conn.execute(
        "INSERT INTO alert_files (alert_id, file_id, linked_at) VALUES (?, ?, ?)",
        (alert_id, file_id, NOW),
    )

    investigation_id = uid()
    conn.execute(
        "INSERT INTO investigations (id, title, description) VALUES (?, ?, ?)",
        (investigation_id, "Investigation", ""),
    )
    conn.execute(
        "INSERT INTO investigation_alerts (investigation_id, alert_id) VALUES (?, ?)",
        (investigation_id, alert_id),
    )
    conn.execute(
        "INSERT INTO investigation_events (investigation_id, event_id) VALUES (?, ?)",
        (investigation_id, event_id),
    )

    assert conn.execute(
        "SELECT COUNT(*) AS n FROM investigation_alerts WHERE investigation_id = ?",
        (investigation_id,),
    ).fetchone()["n"] == 1
    assert conn.execute(
        "SELECT COUNT(*) AS n FROM investigation_events WHERE investigation_id = ?",
        (investigation_id,),
    ).fetchone()["n"] == 1

    quarantine_id = uid()
    conn.execute(
        """
        INSERT INTO quarantine_records
            (id, original_path, stored_path, sha256, quarantine_time, status, related_alert_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (quarantine_id, "/home/user/samples/a.bin", f"/var/lib/cerberus/{quarantine_id}",
         SHA, NOW, "quarantined", alert_id),
    )

    conn.execute("DELETE FROM security_alerts WHERE id = ?", (alert_id,))
    assert conn.execute("SELECT COUNT(*) AS n FROM alert_events").fetchone()["n"] == 0
    assert conn.execute("SELECT COUNT(*) AS n FROM alert_files").fetchone()["n"] == 0
    assert conn.execute("SELECT COUNT(*) AS n FROM investigation_alerts").fetchone()["n"] == 0
    row = conn.execute(
        "SELECT related_alert_id FROM quarantine_records WHERE id = ?",
        (quarantine_id,),
    ).fetchone()
    assert row["related_alert_id"] is None
    assert conn.execute("SELECT COUNT(*) AS n FROM log_events").fetchone()["n"] == 1
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_status_history_and_audit_log(conn: sqlite3.Connection) -> None:
    alert_id = insert_alert(conn)
    conn.execute(
        """
        INSERT INTO alert_status_history
            (id, alert_id, from_status, to_status, changed_at, changed_by, note)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (uid(), alert_id, "new", "under_investigation", LATER, "local-user", "triaged"),
    )
    conn.execute(
        """
        INSERT INTO audit_log (id, entity_type, entity_id, action, actor, detail, recorded_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (uid(), "alert", alert_id, "status_change", "local-user",
         '{"from": "new", "to": "under_investigation"}', LATER),
    )
    assert conn.execute("SELECT COUNT(*) AS n FROM alert_status_history").fetchone()["n"] == 1

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO alert_status_history
                (id, alert_id, from_status, to_status, changed_at, changed_by)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (uid(), alert_id, "new", "bogus", LATER, "local-user"),
        )


def test_detection_rule_definition_must_be_json(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        INSERT INTO detection_rules
            (id, name, description, rule_type, severity, definition)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (uid(), "ssh-brute-force", "Five failures", "threshold", "high",
         '{"count": 5, "window_seconds": 60}'),
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO detection_rules
                (id, name, description, rule_type, severity, definition)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (uid(), "broken", "Broken", "threshold", "low", "{not json}"),
        )
