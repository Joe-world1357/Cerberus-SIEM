"""Repository-backed GUI behaviour (Phase 2 UI wiring)."""

from __future__ import annotations

import pytest

from cerberus.application.config import RETENTION_ENABLED_KEY, RETENTION_EVENTS_DAYS_KEY
from cerberus.application.container import ApplicationContext
from cerberus.bootstrap import AppContainer
from cerberus.dev_seed import seed_demo_data
from cerberus.ui.components.states import PageState
from cerberus.ui.pages import AlertsPage, SettingsPage


@pytest.fixture
def seeded(container: AppContainer) -> AppContainer:
    ok, message = seed_demo_data(container, force=True)
    assert ok, message
    return container


def test_dashboard_shows_real_counts_and_recent_records(window, seeded) -> None:
    page = window.pages["dashboard"]
    page.refresh()
    assert page.alert_metric.value.text() == "2"
    assert page.scan_metric.value.text() == "1"
    assert page.event_metric.value.text() == "3"
    assert page.quarantine_metric.value.text() == "1"
    assert "[DEMO]" in page.findings_body.text()
    assert "[DEMO]" in page.activity_body.text()
    assert page.state_view.current_state is PageState.SUCCESS


def test_alerts_page_populates_table_and_inspector(window, seeded) -> None:
    page = window.pages["alerts"]
    page.refresh()
    assert page.state_view.current_state is PageState.SUCCESS
    assert page.table.row_count == 2
    assert page.inspector_title.text().startswith("[DEMO]")
    assert page.inspector_source.value.text() == "demo-engine"


def test_alert_filters_apply_to_real_records(window, seeded) -> None:
    page = window.pages["alerts"]
    page.refresh()
    page.severity_filter.setCurrentText("High")
    assert page.table.row_count == 1
    assert "Suspicious shell" in page.table.table.item(0, 1).text()

    page.status_filter.setCurrentText("Resolved")
    assert page.table.row_count == 0
    assert page.state_view.current_state is PageState.EMPTY

    page.severity_filter.setCurrentText("All")
    page.status_filter.setCurrentText("All")
    page.search.setText("failed login")
    assert page.table.row_count == 1


def test_activity_page_populates_metrics_and_filters(window, seeded) -> None:
    page = window.pages["activity"]
    page.refresh()
    assert page.state_view.current_state is PageState.SUCCESS
    assert page.table.row_count == 3
    assert page.event_metric.value.text() == "3"
    assert page.source_metric.value.text() == "2"

    page.severity_filter.setCurrentText("High")
    assert page.table.row_count == 1

    page.severity_filter.setCurrentText("All")
    page.source_filter.setCurrentText("auth.log")
    assert page.table.row_count == 1
    assert page.table.table.item(0, 1).text() == "auth.log"


def test_scanning_page_lists_persisted_history(window, seeded) -> None:
    page = window.pages["scanning"]
    page.refresh()
    assert page.state_view.current_state is PageState.SUCCESS
    assert page.history.row_count == 1
    assert page.scan_button.isEnabled() is False


def test_investigations_page_lists_cases_and_timeline(window, seeded) -> None:
    page = window.pages["investigations"]
    page.refresh()
    assert page.state_view.current_state is PageState.SUCCESS
    assert page.table.row_count == 1
    assert page.table.table.item(0, 2).text() == "1"
    assert "[DEMO]" in page.timeline.text()


def test_quarantine_page_lists_records_read_only(window, seeded) -> None:
    page = window.pages["quarantine"]
    page.refresh()
    assert page.state_view.current_state is PageState.SUCCESS
    assert page.table.row_count == 1
    assert not page.verify_button.isEnabled()
    assert not page.restore_button.isEnabled()


def test_reports_page_counts_persisted_rows(window, seeded) -> None:
    page = window.pages["reports"]
    page.refresh()
    assert page.count_tiles["alerts"].value.text() == "2"
    assert page.count_tiles["events"].value.text() == "3"
    assert page.count_tiles["scans"].value.text() == "1"
    assert page.count_tiles["investigations"].value.text() == "1"
    assert not page.export_button.isEnabled()


def test_settings_persists_log_level_and_retention(window, seeded) -> None:
    page = window.pages["settings"]
    assert isinstance(page, SettingsPage)
    page.log_level_combo.setCurrentText("DEBUG")
    assert seeded.context.config is not None
    assert seeded.context.config.log_level() == "DEBUG"

    page.retention_days.setValue(5)
    page.retention_toggle.setChecked(True)
    config = seeded.context.config
    assert config.get_int(RETENTION_EVENTS_DAYS_KEY) == 5
    assert config.get_bool(RETENTION_ENABLED_KEY) is True


def test_pages_report_database_errors_in_the_state_view(qtbot) -> None:
    context = ApplicationContext(error="database is unavailable")
    page = AlertsPage(context=context)
    qtbot.addWidget(page)
    assert page.state_view.current_state is PageState.ERROR
