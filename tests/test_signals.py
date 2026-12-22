"""Unit tests for graceful shutdown signal handling."""

from __future__ import annotations

import signal
from threading import Event

from opsagent.shutdown import install_signal_handlers


def test_signal_handler_sets_stop_event() -> None:
    event = Event()
    original = signal.getsignal(signal.SIGINT)
    try:
        install_signal_handlers(event)
        handler = signal.getsignal(signal.SIGINT)
        assert callable(handler)

        handler(signal.SIGINT, None)

        assert event.is_set()
    finally:
        signal.signal(signal.SIGINT, original)
