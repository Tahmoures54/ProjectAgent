from pms_app.blueprints.auth.helpers.tokens import send_reset_link


def test_reset_link_is_never_logged_outside_local_debug(app, caplog, capsys, monkeypatch):
    token_url = "https://example.test/reset-password/secret-bearer-token"

    with app.app_context():
        monkeypatch.setitem(app.config, "DEBUG", False)
        monkeypatch.setitem(app.config, "DEV_EMAIL_CONSOLE", True)
        send_reset_link("user@example.test", token_url)

    assert token_url not in caplog.text
    assert "secret-bearer-token" not in capsys.readouterr().out


def test_reset_link_console_output_requires_explicit_local_debug(app, capsys, monkeypatch):
    token_url = "http://localhost/reset-password/local-dev-token"

    with app.app_context():
        # Restore shared session-scoped app config after this test.
        monkeypatch.setitem(app.config, "DEBUG", True)
        monkeypatch.setitem(app.config, "DEV_EMAIL_CONSOLE", True)
        send_reset_link("user@example.test", token_url)

    assert token_url in capsys.readouterr().out


def test_reset_link_is_not_printed_when_development_console_is_disabled(app, capsys, monkeypatch):
    token_url = "http://localhost/reset-password/disabled-console-token"

    with app.app_context():
        monkeypatch.setitem(app.config, "DEBUG", True)
        monkeypatch.setitem(app.config, "DEV_EMAIL_CONSOLE", False)
        send_reset_link("user@example.test", token_url)

    assert token_url not in capsys.readouterr().out
