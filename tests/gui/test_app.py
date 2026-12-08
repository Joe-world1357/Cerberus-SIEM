"""Application bootstrap and entry point (FR-P1-001)."""

from __future__ import annotations

from cerberus import __version__
from cerberus.ui import app as app_module
from cerberus.ui.app import build_main_window, create_application, main, qt_identity


def test_create_application_sets_stable_identity(qapp) -> None:
    app = create_application(["cerberus-test"])
    assert app is qapp
    assert app.applicationName() == "Cerberus"
    assert app.organizationName() == "Cerberus Project"
    assert app.applicationVersion() == __version__
    assert qt_identity() == ("Cerberus", "Cerberus Project")


def test_build_main_window_uses_persisted_theme(monkeypatch, qapp, settings) -> None:
    from cerberus.ui.persistence import save_theme_name

    save_theme_name(settings, "light")
    monkeypatch.setattr(app_module, "default_settings", lambda: settings)
    window = build_main_window(qapp)
    try:
        assert window.theme_manager.current.name == "light"
    finally:
        window.close()


def test_main_exits_cleanly_when_another_instance_is_running(
    monkeypatch, qapp, capsys
) -> None:
    monkeypatch.setattr(
        app_module.SingleInstanceGuard, "acquire", lambda self: False
    )
    monkeypatch.setattr(
        app_module.SingleInstanceGuard, "release", lambda self: None
    )
    assert main(["cerberus-test"]) == 0
    assert "already running" in capsys.readouterr().err
