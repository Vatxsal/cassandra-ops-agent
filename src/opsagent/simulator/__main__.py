"""Simulator CLI: ``python -m opsagent.simulator {run,inject,clear}``."""

from __future__ import annotations

import argparse
import logging
import random
import time

from ..config import get_settings
from ..db.models import FaultCause, FaultType
from . import engine
from .faults import clear_server_fault, inject_fault

_LOG = logging.getLogger("opsagent.simulator")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m opsagent.simulator",
        description="Fake metric simulator and fault injector.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("run", help="seed servers and tick forever")

    inject = sub.add_parser("inject", help="inject a fault on one server")
    inject.add_argument("--server", required=True, help="server id, e.g. web-01")
    inject.add_argument(
        "--type",
        required=True,
        dest="fault_type",
        choices=[fault.value for fault in FaultType],
    )
    inject.add_argument("--cause", choices=[cause.value for cause in FaultCause], default=None)
    inject.add_argument("--severity", type=float, default=0.9)

    clear = sub.add_parser("clear", help="clear the fault on one server")
    clear.add_argument("--server", required=True, help="server id, e.g. web-01")
    return parser


def _run() -> None:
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
            _LOG.info("tick %d: %d sample(s)", tick_no, len(samples))
            time.sleep(settings.sim_tick_seconds)
    except KeyboardInterrupt:
        _LOG.info("simulator stopped after %d tick(s)", tick_no)


def _inject(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    try:
        fault = inject_fault(args.server, args.fault_type, args.cause, args.severity)
    except ValueError as exc:
        parser.error(str(exc))
    print(
        f"injected {fault.fault_type.value} fault (cause={fault.cause.value}, "
        f"severity={fault.severity}) on {fault.server_id}"
    )


def _clear(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    try:
        clear_server_fault(args.server)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"cleared fault on {args.server}")


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    if args.command == "run":
        _run()
    elif args.command == "inject":
        _inject(args, parser)
    else:
        _clear(args, parser)


if __name__ == "__main__":
    main()
