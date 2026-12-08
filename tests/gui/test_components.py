"""Reusable component behaviour (FR-P1-004)."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent

from cerberus.domain.enums import FileVerdict, HealthStatus, Severity
from cerberus.ui.components.badges import (
    SeverityBadge,
    StatusBadge,
    StatusPill,
    StreamPill,
    VerdictBadge,
)
from cerberus.ui.components.buttons import (
    danger_button,
    ghost_button,
    primary_button,
    secondary_button,
)
from cerberus.ui.components.dialogs import ConfirmDialog, MessageDialog
from cerberus.ui.components.dropzone import DropZone
from cerberus.ui.components.empty import EmptyState
from cerberus.ui.components.filters import FilterBar
from cerberus.ui.components.layout import Card, DetailField, InfoBanner, PageHeader
from cerberus.ui.components.metrics import UNAVAILABLE, MetricTile
from cerberus.ui.components.tables import DataTable
from cerberus.ui.components.toast import ToastHost


@pytest.mark.parametrize("severity", list(Severity))
def test_severity_badge_uses_domain_value(qtbot, severity: Severity) -> None:
    badge = SeverityBadge(severity)
    qtbot.addWidget(badge)
    assert badge.text() == severity.value.upper()
    assert badge.property("severity") == severity.value
    assert severity.value in badge.accessibleName()


@pytest.mark.parametrize(
    ("verdict", "tone"),
    [
        (FileVerdict.KNOWN_MALICIOUS, "malicious"),
        (FileVerdict.SUSPICIOUS, "suspicious"),
        (FileVerdict.CLEAN, "clean"),
        (FileVerdict.INCONCLUSIVE, "unknown"),
        (FileVerdict.SCAN_ERROR, "error"),
        (FileVerdict.SKIPPED, "unknown"),
    ],
)
def test_verdict_badge_maps_to_display_tone(
    qtbot, verdict: FileVerdict, tone: str
) -> None:
    badge = VerdictBadge(verdict)
    qtbot.addWidget(badge)
    assert badge.property("verdict") == tone
    assert badge.text() == verdict.value.replace("_", " ").upper()


def test_status_badge_and_pill(qtbot) -> None:
    badge = StatusBadge(HealthStatus.UNAVAILABLE)
    pill = StatusPill("Monitoring unavailable", status="unavailable")
    qtbot.addWidget(badge)
    qtbot.addWidget(pill)
    assert badge.status is HealthStatus.UNAVAILABLE
    assert badge.text() == "Unavailable"
    assert pill.property("status") == "unavailable"


def test_stream_pill_has_stateful_dot(qtbot) -> None:
    pill = StreamPill("Event stream: unavailable", state="unavailable")
    qtbot.addWidget(pill)
    assert pill.property("state") == "unavailable"
    pill.set_state("active", "Event stream: active")
    assert pill.text.text() == "Event stream: active"
    assert pill.dot.property("state") == "active"


def test_button_roles(qtbot) -> None:
    buttons = (
        (primary_button("Primary"), "PrimaryButton"),
        (secondary_button("Secondary"), "SecondaryButton"),
        (ghost_button("Ghost"), "GhostButton"),
        (danger_button("Danger"), "DangerButton"),
    )
    for button, object_name in buttons:
        qtbot.addWidget(button)
        assert button.objectName() == object_name
        assert button.accessibleName() == button.text()


def test_button_factory_respects_disabled_state(qtbot) -> None:
    button = primary_button("Start", enabled=False, tooltip="Not yet")
    qtbot.addWidget(button)
    assert not button.isEnabled()
    assert button.toolTip() == "Not yet"


def test_page_header_uppercases_display_but_keeps_accessible_title(qtbot) -> None:
    header = PageHeader("File Scanning", "Scan files")
    qtbot.addWidget(header)
    assert header.title_label.text() == "FILE SCANNING"
    assert header.title_label.accessibleName() == "File Scanning"

    header.set_title("Log Analysis")
    assert header.title_label.text() == "LOG ANALYSIS"


def test_card_accepts_a_grid_layout(qtbot) -> None:
    from PySide6.QtWidgets import QGridLayout

    card = Card("Scan target", "Selection is real")
    card.add_layout(QGridLayout())
    qtbot.addWidget(card)
    assert card.title_label.text() == "SCAN TARGET"


def test_detail_field_marks_unknown_values(qtbot) -> None:
    field = DetailField("Last event")
    qtbot.addWidget(field)
    assert field.value.text() == "\u2014"
    field.set_value("never")
    assert field.value.text() == "never"


def test_info_banner_kind_property(qtbot) -> None:
    banner = InfoBanner("Not available", "warning")
    qtbot.addWidget(banner)
    assert banner.property("kind") == "warning"
    assert banner.label.text() == "Not available"


def test_metric_tile_never_invents_a_value(qtbot) -> None:
    tile = MetricTile("Active alerts", accent="danger")
    qtbot.addWidget(tile)
    assert tile.value.text() == UNAVAILABLE
    tile.set_value("3", "from a real service")
    assert tile.value.text() == "3"
    assert tile.hint.text() == "from a real service"


def test_data_table_starts_empty_and_validates_rows(qtbot) -> None:
    table = DataTable(("A", "B"), empty_title="No rows", empty_message="Nothing here")
    qtbot.addWidget(table)
    assert table.row_count == 0
    assert "No rows" in table.empty.text()

    table.set_rows([("1", "2")])
    assert table.row_count == 1
    assert table.table.item(0, 1).text() == "2"

    table.clear()
    assert table.row_count == 0


def test_data_table_rejects_malformed_rows(qtbot) -> None:
    table = DataTable(("A", "B"))
    qtbot.addWidget(table)
    with pytest.raises(ValueError, match="expected 2"):
        table.set_rows([("only-one",)])


def test_filter_bar_can_be_disabled_with_a_reason(qtbot) -> None:
    bar = FilterBar()
    search = bar.add_search("Search alerts")
    combo = bar.add_filter("SEVERITY", ["All", "High"])
    bar.set_controls_enabled(False, "Arrives in Phase 6")
    qtbot.addWidget(bar)
    assert not search.isEnabled()
    assert not combo.isEnabled()
    assert search.toolTip() == "Arrives in Phase 6"
    assert combo.toolTip() == "Arrives in Phase 6"


def test_empty_state_exposes_title_and_message(qtbot) -> None:
    state = EmptyState("No alerts", "Nothing to review")
    qtbot.addWidget(state)
    assert state.title_label.text() == "No alerts"
    assert state.message_label.text() == "Nothing to review"


def test_confirm_dialog_requires_an_explicit_answer(qtbot) -> None:
    dialog = ConfirmDialog("Quarantine file", "Move this file?", destructive=True)
    qtbot.addWidget(dialog)
    assert dialog.confirm_button.objectName() == "DangerButton"

    dialog.confirm_button.click()
    assert dialog.result() == ConfirmDialog.DialogCode.Accepted


def test_message_dialog_closes_with_ok(qtbot) -> None:
    dialog = MessageDialog("Unavailable", "No engine is connected")
    qtbot.addWidget(dialog)
    dialog.ok_button.click()
    assert dialog.result() == MessageDialog.DialogCode.Accepted


def test_toast_host_tracks_and_dismisses_notifications(qtbot) -> None:
    host = ToastHost()
    qtbot.addWidget(host)
    host.show()

    toast = host.show_toast("Saved", "success", timeout_ms=0)
    qtbot.wait(10)
    assert toast in host.active_toasts

    toast.close_button.click()
    qtbot.wait(10)
    assert toast not in host.active_toasts


def test_drop_zone_reports_local_file(qtbot, tmp_path) -> None:
    zone = DropZone()
    qtbot.addWidget(zone)
    target = tmp_path / "sample.bin"
    target.write_bytes(b"x")

    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(target))])
    event = QDropEvent(
        QPointF(4, 4),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    with qtbot.waitSignal(zone.pathDropped, timeout=500) as blocker:
        zone.dropEvent(event)
    assert blocker.args == [str(target)]
