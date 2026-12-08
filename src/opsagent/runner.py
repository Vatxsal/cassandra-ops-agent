"""Combined runner: seed servers, then tick the simulator and detector forever.

Run with ``python -m opsagent.runner``. Stop with Ctrl+C.
"""

from __future__ import annotations

import logging
import random
import time

from .config import get_settings
from .detector.runner import detect_once
from .simulator import engine

_LOG = logging.getLogger("opsagent.runner")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = get_settings()
    rng = random.Random()

    baselines = engine.seed_servers()
    _LOG.info("seeded %d servers", len(baselines))

    tick_no = 0
    try:
        while True:
            tick_no += 1
            samples = engine.tick(rng)
            created = detect_once()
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
