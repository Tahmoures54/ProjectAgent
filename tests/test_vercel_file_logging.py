from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import app as entrypoint


def test_vercel_uses_console_logging_without_creating_read_only_project_logs(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("PMS_LOG_DIR", raising=False)

    assert entrypoint.get_logs_directory() == Path("/tmp/project-agent/logs")

    logger = Mock()
    runtime_app = SimpleNamespace(logger=logger)

    def unexpected_file_handler(*args, **kwargs):
        raise AssertionError("Vercel must not create a rotating file handler")

    monkeypatch.setattr(entrypoint, "RotatingFileHandler", unexpected_file_handler)
    entrypoint.configure_app_logging(runtime_app)

    logger.info.assert_called_once()

def test_vercel_env_marker_uses_console_logging_without_vercel_flag(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.delenv("PMS_LOG_DIR", raising=False)

    assert entrypoint.get_logs_directory() == Path("/tmp/project-agent/logs")

    logger = Mock()
    runtime_app = SimpleNamespace(logger=logger)

    def unexpected_file_handler(*args, **kwargs):
        raise AssertionError("Vercel must not create a rotating file handler")

    monkeypatch.setattr(entrypoint, "RotatingFileHandler", unexpected_file_handler)
    entrypoint.configure_app_logging(runtime_app)

    logger.info.assert_called_once()
