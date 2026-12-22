"""Combined runner: seed servers, then tick the simulator and detector forever.

Run with ``python -m opsagent.runner``. SIGTERM/SIGINT stop it cleanly after the
current iteration. Transient Cassandra errors are retried with exponential backoff.
"""

from __future__ import annotations

import logging
import random
from threading import Event

from cassandra import DriverException
from cassandra.cluster import NoHostAvailable

from .config import get_settings
from .detector.runner import detect_once
from .logging_setup import setup_logging
from .shutdown import install_signal_handlers
from .simulator import engine

_LOG = logging.getLogger("opsagent.runner")

_INITIAL_BACKOFF_SECONDS = 1.0
_MAX_BACKOFF_SECONDS = 30.0
_TRANSIENT_ERRORS = (DriverException, NoHostAvailable)


def next_backoff(current: float) -> float:
    """Return the next exponential backoff delay, capped at 30 seconds."""
    return min(current * 2, _MAX_BACKOFF_SECONDS)


def main(stop_event: Event | None = None) -> None:
    setup_logging()
    event = stop_event if stop_event is not None else Event()
    install_signal_handlers(event)

    settings = get_settings()
    rng = random.Random()

    baselines = engine.seed_servers()
    _LOG.info("seeded %d servers", len(baselines))

    tick_no = 0
    backoff = _INITIAL_BACKOFF_SECONDS
    try:
        while not event.is_set():
            try:
                samples = engine.tick(rng)
                created = detect_once()
            except _TRANSIENT_ERRORS as exc:
                _LOG.warning(
                    "transient Cassandra error (%s): %s; retrying in %.0fs",
                    type(exc).__name__,
                    exc,
                    backoff,
                )
                if event.wait(backoff):
                    break
                backoff = next_backoff(backoff)
                continue

            tick_no += 1
            backoff = _INITIAL_BACKOFF_SECONDS
            _LOG.info(
                "tick %d: %d sample(s), %d new incident(s)",
                tick_no,
                len(samples),
                len(created),
            )
            event.wait(settings.sim_tick_seconds)
    except KeyboardInterrupt:
        event.set()

    _LOG.info("runner stopped after %d tick(s)", tick_no)


if __name__ == "__main__":
    main()
