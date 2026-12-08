"""The five mandatory UI states (FR-P1-006)."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QPushButton

from cerberus.ui.components.states import PageState, StateView


def test_state_view_starts_in_initial_state(qtbot) -> None:
    view = StateView()
    qtbot.addWidget(view)
    assert view.current_state is PageState.INITIAL


def test_all_five_states_are_supported(qtbot) -> None:
    content = QLabel("real content")
    view = StateView(content)
    qtbot.addWidget(view)

    view.set_state(PageState.LOADING)
    assert view.current_state is PageState.LOADING
    assert view.currentWidget() is not content

    view.set_state(PageState.EMPTY)
    assert view.current_state is PageState.EMPTY
    assert view.currentWidget() is not content

    view.set_state(PageState.ERROR)
    assert view.current_state is PageState.ERROR
    assert view.currentWidget() is not content

    view.set_state(PageState.SUCCESS)
    assert view.current_state is PageState.SUCCESS
    assert view.currentWidget() is content

    view.set_state(PageState.INITIAL)
    assert view.current_state is PageState.INITIAL


def test_default_copy_is_title_and_message_not_icon(qtbot) -> None:
    view = StateView()
    qtbot.addWidget(view)

    view.set_state(PageState.EMPTY)
    texts = {label.text() for label in view.findChildren(QLabel)}
    assert "Nothing to show" in texts
    assert "No records are available yet." in texts


def test_custom_empty_copy_is_applied(qtbot) -> None:
    view = StateView()
    qtbot.addWidget(view)
    view.show_empty("No scans", "Run a scan after Phase 3.")
    texts = {label.text() for label in view.findChildren(QLabel)}
    assert "No scans" in texts
    assert "Run a scan after Phase 3." in texts


def test_error_state_exposes_retry_signal(qtbot) -> None:
    view = StateView()
    qtbot.addWidget(view)
    view.show_error("Failure", "Could not load.")

    retry = next(
        button for button in view.findChildren(QPushButton) if button.text() == "Retry"
    )
    with qtbot.waitSignal(view.retryRequested, timeout=500):
        retry.click()


def test_content_can_be_replaced_in_success_state(qtbot) -> None:
    first = QLabel("first")
    second = QLabel("second")
    view = StateView(first)
    qtbot.addWidget(view)
    view.set_state(PageState.SUCCESS)

    view.set_content(second)
    assert view.content is second
    assert view.currentWidget() is second
