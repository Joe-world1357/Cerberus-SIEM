"""All nine page layouts and their honest unavailable states."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QTableWidget

from cerberus.ui.components.states import PageState, StateView
from cerberus.ui.components.tables import DataTable
from cerberus.ui.main_window import PAGE_ORDER
from cerberus.ui.pages import (
    ActivityPage,
    AlertsPage,
    BasePage,
    DashboardPage,
    InvestigationsPage,
    LogAnalysisPage,
    QuarantinePage,
    ReportsPage,
    ScanningPage,
    SettingsPage,
)

EXPECTED_TYPES = {
    "dashboard": DashboardPage,
    "scanning": ScanningPage,
    "alerts": AlertsPage,
    "activity": ActivityPage,
    "log_analysis": LogAnalysisPage,
    "investigations": InvestigationsPage,
    "quarantine": QuarantinePage,
    "reports": ReportsPage,
    "settings": SettingsPage,
}

DATA_PAGES = (
    "scanning",
    "alerts",
    "activity",
    "log_analysis",
    "investigations",
    "quarantine",
    "reports",
)


def test_all_nine_pages_are_constructed(window) -> None:
    assert {key for key, _title in PAGE_ORDER} == set(EXPECTED_TYPES)
    for key, expected_type in EXPECTED_TYPES.items():
        page = window.pages[key]
        assert isinstance(page, BasePage)
        assert isinstance(page, expected_type)


@pytest.mark.parametrize("key", DATA_PAGES)
def test_data_pages_start_in_an_explicit_empty_state(window, key: str) -> None:
    page = window.pages[key]
    state_view = getattr(page, "state_view", None)
    assert isinstance(state_view, StateView)
    assert state_view.current_state is PageState.EMPTY


def test_dashboard_reports_real_zero_counts_for_an_empty_database(window) -> None:
    page = window.pages["dashboard"]
    assert isinstance(page, DashboardPage)
    assert page.state_view.current_state is PageState.SUCCESS
    for metric in (
        page.alert_metric,
        page.scan_metric,
        page.event_metric,
        page.quarantine_metric,
    ):
        assert metric.value.text() == "0"


def test_no_page_contains_prepopulated_table_rows(window) -> None:
    for key in DATA_PAGES:
        page = window.pages[key]
        table = getattr(page, "table", None)
        if isinstance(table, DataTable):
            assert table.row_count == 0
    for table in window.findChildren(QTableWidget):
        assert table.rowCount() == 0


def test_scanning_page_never_pretends_to_scan(window) -> None:
    page = window.pages["scanning"]
    assert isinstance(page, ScanningPage)
    assert page.scan_button.isEnabled() is False
    assert page.scan_button.toolTip()
    assert page.path_input.text() == ""
    assert page.drop_zone.acceptDrops()


def test_alert_filters_are_wired_to_the_local_database(window) -> None:
    page = window.pages["alerts"]
    assert isinstance(page, AlertsPage)
    assert page.search.isEnabled()
    assert page.severity_filter.isEnabled()
    assert page.status_filter.isEnabled()
    assert page.source_filter.isEnabled()


def test_reports_never_offer_a_partial_export(window) -> None:
    page = window.pages["reports"]
    assert isinstance(page, ReportsPage)
    assert not page.export_button.isEnabled()
    assert not page.browse_button.isEnabled()
    assert not page.format_combo.isEnabled()
    assert all(not box.isEnabled() for box in page.section_boxes.values())


def test_settings_enables_appearance_and_logging_only(window) -> None:
    page = window.pages["settings"]
    assert isinstance(page, SettingsPage)
    assert page.theme_combo.isEnabled()
    assert page.log_level_combo.isEnabled()
    for control in (
        page.monitoring_toggle,
        page.scan_toggle,
        page.online_toggle,
        page.telemetry_toggle,
        page.update_button,
    ):
        assert not control.isEnabled()
        assert control.toolTip()


def test_dashboard_system_rows_are_real_runtime_values(window) -> None:
    page = window.pages["dashboard"]
    assert isinstance(page, DashboardPage)
    rows = dict(page.system_rows())
    assert rows["Application"].startswith("Cerberus ")
    assert rows["Python"]
    assert rows["Qt"]
