"""Combined runner: seed servers, then tick the simulator and detector forever.

Run with ``python -m opsagent.runner``. Stop with Ctrl+C. Transient Cassandra
errors are logged and retried with exponential backoff; they never stop the loop.
"""

from __future__ import annotations

import logging
import random
import time

from cassandra import DriverException
from cassandra.cluster import NoHostAvailable

from .config import get_settings
from .detector.runner import detect_once
from .simulator import engine

_LOG = logging.getLogger("opsagent.runner")

_INITIAL_BACKOFF_SECONDS = 1.0
_MAX_BACKOFF_SECONDS = 30.0
_TRANSIENT_ERRORS = (DriverException, NoHostAvailable)


def next_backoff(current: float) -> float:
    """Return the next exponential backoff delay, capped at 30 seconds."""
    return min(current * 2, _MAX_BACKOFF_SECONDS)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = get_settings()
    rng = random.Random()

    baselines = engine.seed_servers()
    _LOG.info("seeded %d servers", len(baselines))

    tick_no = 0
    backoff = _INITIAL_BACKOFF_SECONDS
    try:
        while True:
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
                time.sleep(backoff)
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
            time.sleep(settings.sim_tick_seconds)
    except KeyboardInterrupt:
        _LOG.info("runner stopped after %d tick(s)", tick_no)


if __name__ == "__main__":
    main()
