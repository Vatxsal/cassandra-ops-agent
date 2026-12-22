"""Graceful shutdown helpers for the long-running runner and worker."""

from __future__ import annotations

import signal
from threading import Event


def install_signal_handlers(stop_event: Event) -> None:
    """Make SIGTERM/SIGINT set ``stop_event`` so the loop can exit cleanly."""

    def _handle(_signum: int, _frame: object) -> None:
        stop_event.set()

    for name in ("SIGTERM", "SIGINT"):
        signum = getattr(signal, name, None)
        if signum is None:
            continue
        try:
            signal.signal(signum, _handle)
        except (ValueError, OSError):
            # Not available in this thread/platform (e.g. some Windows signals).
            continue
