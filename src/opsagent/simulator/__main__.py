"""Simulator CLI: ``python -m opsagent.simulator {run,inject,clear}``."""

from __future__ import annotations

import argparse
import logging
import random
import time
from datetime import UTC, datetime

from ..config import get_settings
from ..db import repo
from ..db.models import Fault, FaultCause, FaultType
from . import engine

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


def _require_server(parser: argparse.ArgumentParser, server_id: str) -> None:
    if repo.get_server(server_id) is None:
        parser.error(f"unknown server id: {server_id} (run `... run` to seed servers)")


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
    _require_server(parser, args.server)
    if not 0.0 <= args.severity <= 1.0:
        parser.error("--severity must be between 0.0 and 1.0")

    fault_type = FaultType(args.fault_type)
    cause = FaultCause(args.cause) if args.cause is not None else FaultCause.DEFAULT
    if fault_type != FaultType.HIGH_CPU:
        cause = FaultCause.DEFAULT

    repo.set_fault(
        Fault(
            server_id=args.server,
            fault_type=fault_type,
            cause=cause,
            severity=args.severity,
            started_at=datetime.now(UTC),
        )
    )
    print(
        f"injected {fault_type.value} fault (cause={cause.value}, "
        f"severity={args.severity}) on {args.server}"
    )


def _clear(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    _require_server(parser, args.server)
    repo.clear_fault(args.server)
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
