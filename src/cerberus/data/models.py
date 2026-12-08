"""SQLAlchemy models mirroring the reference schema (FR-P2-003, FR-P2-005).

The Alembic revision is the sole authority for creating the schema; these mappings exist
so repositories can read and write typed rows. Column names, constraints, and delete
actions follow ``docs/schema/0001_initial.sql``.
"""

from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

NOW_SQL = "(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))"


class Base(DeclarativeBase):
    pass


class ScanResultModel(Base):
    __tablename__ = "scan_results"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    target_path: Mapped[str] = mapped_column(Text, nullable=False)
    scan_type: Mapped[str] = mapped_column(Text, nullable=False)
    started_at: Mapped[str] = mapped_column(Text, nullable=False)
    completed_at: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    files_scanned: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    threats_detected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    errors_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))

    files: Mapped[list[FileMetadataModel]] = relationship(
        back_populates="scan",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        CheckConstraint("scan_type IN ('file', 'folder')", name="ck_scan_type"),
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_scan_status",
        ),
        CheckConstraint("files_scanned >= 0", name="ck_scan_files"),
        CheckConstraint("threats_detected >= 0", name="ck_scan_threats"),
        CheckConstraint("errors_count >= 0", name="ck_scan_errors"),
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name="ck_scan_completed_after_start",
        ),
        Index("idx_scan_results_target", "target_path"),
        Index("idx_scan_results_started", "started_at"),
        Index("idx_scan_results_status", "status"),
    )


class FileMetadataModel(Base):
    __tablename__ = "file_metadata"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    scan_id: Mapped[str | None] = mapped_column(
        ForeignKey("scan_results.id", ondelete="CASCADE")
    )
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    extension: Mapped[str] = mapped_column(Text, nullable=False, default="")
    modified_at: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str | None] = mapped_column(Text)
    sha256: Mapped[str | None] = mapped_column(Text)
    scan_status: Mapped[str] = mapped_column(Text, nullable=False)
    detection_name: Mapped[str | None] = mapped_column(Text)
    detection_source: Mapped[str | None] = mapped_column(Text)
    error_detail: Mapped[str | None] = mapped_column(Text)

    scan: Mapped[ScanResultModel | None] = relationship(back_populates="files")

    __table_args__ = (
        CheckConstraint("file_size >= 0", name="ck_file_size"),
        CheckConstraint(
            "sha256 IS NULL OR (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*')",
            name="ck_file_sha256",
        ),
        CheckConstraint(
            "scan_status IN ('known_malicious', 'suspicious', 'clean', "
            "'inconclusive', 'scan_error', 'skipped')",
            name="ck_file_verdict",
        ),
        UniqueConstraint("scan_id", "file_path", name="uq_file_scan_path"),
        Index("idx_file_metadata_scan", "scan_id"),
        Index("idx_file_metadata_sha256", "sha256"),
        Index("idx_file_metadata_status", "scan_status"),
    )


class LogEventModel(Base):
    __tablename__ = "log_events"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    timestamp: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(Text, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    raw_data: Mapped[str | None] = mapped_column(Text)
    host: Mapped[str | None] = mapped_column(Text)
    event_metadata: Mapped[str] = mapped_column("metadata", Text, nullable=False, default="{}")
    recorded_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))

    alerts: Mapped[list[SecurityAlertModel]] = relationship(
        secondary="alert_events",
        back_populates="events",
        viewonly=True,
    )

    __table_args__ = (
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low', 'info')",
            name="ck_event_severity",
        ),
        CheckConstraint("json_valid(metadata)", name="ck_event_metadata_json"),
        Index("idx_log_events_timestamp", "timestamp"),
        Index("idx_log_events_source", "source"),
        Index("idx_log_events_category_type", "category", "event_type"),
        Index("idx_log_events_severity", "severity"),
    )


class SecurityAlertModel(Base):
    __tablename__ = "security_alerts"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(Text, nullable=False)
    detection_source: Mapped[str] = mapped_column(Text, nullable=False)
    detection_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="new")
    created_at: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    related_scan_id: Mapped[str | None] = mapped_column(
        ForeignKey("scan_results.id", ondelete="SET NULL")
    )

    events: Mapped[list[LogEventModel]] = relationship(
        secondary="alert_events",
        back_populates="alerts",
        order_by="LogEventModel.timestamp",
    )

    __table_args__ = (
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low', 'info')",
            name="ck_alert_severity",
        ),
        CheckConstraint(
            "status IN ('new', 'under_investigation', 'resolved', 'false_positive')",
            name="ck_alert_status",
        ),
        CheckConstraint("json_valid(evidence)", name="ck_alert_evidence_json"),
        CheckConstraint("updated_at >= created_at", name="ck_alert_timestamps"),
        Index("idx_alerts_status", "status"),
        Index("idx_alerts_severity", "severity"),
        Index("idx_alerts_created_at", "created_at"),
        Index("idx_alerts_detection_source", "detection_source"),
        Index("idx_alerts_scan", "related_scan_id"),
    )


class AlertEventLink(Base):
    __tablename__ = "alert_events"

    alert_id: Mapped[str] = mapped_column(
        ForeignKey("security_alerts.id", ondelete="CASCADE"), primary_key=True
    )
    event_id: Mapped[str] = mapped_column(
        ForeignKey("log_events.id", ondelete="CASCADE"), primary_key=True
    )
    linked_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))
    note: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (Index("idx_alert_events_event", "event_id"),)


class AlertFileLink(Base):
    __tablename__ = "alert_files"

    alert_id: Mapped[str] = mapped_column(
        ForeignKey("security_alerts.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[str] = mapped_column(
        ForeignKey("file_metadata.id", ondelete="CASCADE"), primary_key=True
    )
    linked_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))

    __table_args__ = (Index("idx_alert_files_file", "file_id"),)


class DetectionRuleModel(Base):
    __tablename__ = "detection_rules"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    rule_type: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))
    updated_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))

    __table_args__ = (
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low', 'info')",
            name="ck_rule_severity",
        ),
        CheckConstraint("enabled IN (0, 1)", name="ck_rule_enabled"),
        CheckConstraint("json_valid(definition)", name="ck_rule_definition_json"),
        CheckConstraint("version >= 1", name="ck_rule_version"),
        CheckConstraint("updated_at >= created_at", name="ck_rule_timestamps"),
    )


class InvestigationModel(Base):
    __tablename__ = "investigations"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="open")
    created_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))
    updated_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))

    alerts: Mapped[list[SecurityAlertModel]] = relationship(
        secondary="investigation_alerts",
        order_by="SecurityAlertModel.created_at",
    )
    events: Mapped[list[LogEventModel]] = relationship(
        secondary="investigation_events",
        order_by="LogEventModel.timestamp",
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'in_progress', 'closed')", name="ck_investigation_status"
        ),
        CheckConstraint("updated_at >= created_at", name="ck_investigation_timestamps"),
    )


class InvestigationAlertLink(Base):
    __tablename__ = "investigation_alerts"

    investigation_id: Mapped[str] = mapped_column(
        ForeignKey("investigations.id", ondelete="CASCADE"), primary_key=True
    )
    alert_id: Mapped[str] = mapped_column(
        ForeignKey("security_alerts.id", ondelete="CASCADE"), primary_key=True
    )
    linked_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))

    __table_args__ = (Index("idx_investigation_alerts_alert", "alert_id"),)


class InvestigationEventLink(Base):
    __tablename__ = "investigation_events"

    investigation_id: Mapped[str] = mapped_column(
        ForeignKey("investigations.id", ondelete="CASCADE"), primary_key=True
    )
    event_id: Mapped[str] = mapped_column(
        ForeignKey("log_events.id", ondelete="CASCADE"), primary_key=True
    )
    linked_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))

    __table_args__ = (Index("idx_investigation_events_event", "event_id"),)


class QuarantineRecordModel(Base):
    __tablename__ = "quarantine_records"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    original_path: Mapped[str] = mapped_column(Text, nullable=False)
    stored_path: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    original_permissions: Mapped[str | None] = mapped_column(Text)
    quarantine_time: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    related_alert_id: Mapped[str | None] = mapped_column(
        ForeignKey("security_alerts.id", ondelete="SET NULL")
    )
    restored_at: Mapped[str | None] = mapped_column(Text)
    error_detail: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint(
            "length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'",
            name="ck_quarantine_sha256",
        ),
        CheckConstraint(
            "status IN ('quarantined', 'restored', 'restore_failed', 'quarantine_failed')",
            name="ck_quarantine_status",
        ),
        CheckConstraint(
            "restored_at IS NULL OR restored_at >= quarantine_time",
            name="ck_quarantine_restored_after",
        ),
        Index("idx_quarantine_sha256", "sha256"),
        Index("idx_quarantine_status", "status"),
        Index("idx_quarantine_alert", "related_alert_id"),
    )


class AlertStatusHistoryModel(Base):
    __tablename__ = "alert_status_history"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    alert_id: Mapped[str] = mapped_column(
        ForeignKey("security_alerts.id", ondelete="CASCADE"), nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(Text)
    to_status: Mapped[str] = mapped_column(Text, nullable=False)
    changed_at: Mapped[str] = mapped_column(Text, nullable=False)
    changed_by: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        Index("idx_alert_status_history_alert", "alert_id", "changed_at"),
    )


class AuditLogModel(Base):
    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    entity_type: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[str] = mapped_column(Text, nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    actor: Mapped[str] = mapped_column(Text, nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    recorded_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))

    __table_args__ = (
        CheckConstraint("json_valid(detail)", name="ck_audit_detail_json"),
        Index("idx_audit_log_entity", "entity_type", "entity_id", "recorded_at"),
    )


class AppSettingModel(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text(NOW_SQL))

    __table_args__ = (CheckConstraint("json_valid(value)", name="ck_setting_json"),)
