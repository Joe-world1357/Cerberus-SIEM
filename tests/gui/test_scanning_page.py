"""Repository-backed scanning page behaviour (Phase 3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from cerberus.application.container import ApplicationContext
from cerberus.application.scanner import LocalFileScanner
from cerberus.application.scanning import ScanService
from cerberus.bootstrap import AppContainer
from cerberus.contracts.types import ComponentHealth, EngineDetection
from cerberus.domain.enums import FileVerdict, HealthStatus
from cerberus.ui.components.states import PageState
from cerberus.ui.pages import ScanningPage


class FakeEngine:
    def name(self) -> str:
        return "fake-engine"

    def health(self) -> ComponentHealth:
        return ComponentHealth(
            component="fake-engine", status=HealthStatus.HEALTHY, detail="test double"
        )

    def scan_file(self, path: Path) -> EngineDetection:
        if path.suffix == ".bad":
            return EngineDetection(
                verdict=FileVerdict.KNOWN_MALICIOUS,
                detection_name="Test.Signature",
                detection_source="fake-engine",
            )
        return EngineDetection(verdict=FileVerdict.CLEAN, detection_source="fake-engine")


@pytest.fixture
def scanning_page(window):
    return window.pages["scanning"]


@pytest.fixture
def seeded(container: AppContainer) -> AppContainer:
    from cerberus.dev_seed import seed_demo_data

    ok, message = seed_demo_data(container, force=True)
    assert ok, message
    return container


def test_scanning_page_is_empty_and_engine_is_unavailable(scanning_page) -> None:
    page = scanning_page
    page.refresh()
    assert page.state_view.current_state is PageState.EMPTY
    assert page.scan_button.isEnabled() is False
    assert page.scan_button.toolTip()


def test_exclusions_persist_and_reject_invalid_input(
    scanning_page, container: AppContainer
) -> None:
    page = scanning_page
    config = container.context.config
    assert config is not None

    page.exclusions_input.setText("*.tmp, node_modules")
    page.exclusions_input.editingFinished.emit()
    assert config.scan_exclusions() == ("*.tmp", "node_modules")
    assert page.exclusions_status.text().startswith("2 exclusions active")

    page.exclusions_input.setText("/")
    page.exclusions_input.editingFinished.emit()
    assert config.scan_exclusions() == ("*.tmp", "node_modules")
    assert "not saved" in page.exclusions_status.text().lower()


def test_scan_runs_with_injected_engine_and_fills_history(
    window,
    container: AppContainer,
    qtbot,
    tmp_path: Path,
) -> None:
    target = tmp_path / "target"
    target.mkdir()
    (target / "one.txt").write_text("one", encoding="utf-8")
    (target / "two.bad").write_bytes(b"two")
    assert container.store is not None
    container.context.scan_service = ScanService(
        container.store, LocalFileScanner(FakeEngine())
    )

    page = window.pages["scanning"]
    page.refresh()
    page.kind_combo.setCurrentText("Folder")
    page.path_input.setText(str(target))
    assert page.scan_button.isEnabled() is True

    page.scan_button.click()
    qtbot.waitUntil(lambda: not page.is_scanning, timeout=15000)

    assert page.history.row_count == 1
    assert page.files_table.row_count == 2
    assert page.progress_bar.value() == 100
    assert "threats" in page.scan_status.text().lower()


def test_scan_history_selects_file_metadata(window, seeded) -> None:
    page = window.pages["scanning"]
    page.refresh()
    assert page.history.row_count == 1
    assert page.files_table.row_count == 2


def test_scanning_page_shows_database_error(qtbot) -> None:
    page = ScanningPage(context=ApplicationContext(error="database is unavailable"))
    qtbot.addWidget(page)
    assert page.state_view.current_state is PageState.ERROR
