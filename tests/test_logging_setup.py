"""Unit tests for JSON logging setup."""

from __future__ import annotations

import json
import logging

from opsagent import logging_setup
from opsagent.config import Settings


def test_json_logging_emits_one_json_object(monkeypatch, capsys) -> None:
    monkeypatch.setattr(logging_setup, "get_settings", lambda: Settings(log_format="json"))
    root = logging.getLogger()
    saved_handlers = list(root.handlers)
    saved_level = root.level

    try:
        logging_setup.setup_logging()
        logging.getLogger("opsagent.test").info("hello %s", "world")
        captured = capsys.readouterr().out
        lines = [line for line in captured.splitlines() if line.strip()]
        assert lines

        payload = json.loads(lines[-1])
        assert payload["severity"] == "INFO"
        assert payload["message"] == "hello world"
        assert payload["logger"] == "opsagent.test"
        assert "time" in payload
    finally:
        root.handlers.clear()
        root.handlers.extend(saved_handlers)
        root.setLevel(saved_level)
