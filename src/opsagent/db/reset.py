"""Reset demo data. Run with ``python -m opsagent.db.reset [--yes] [--all]``.

Truncates the fault/incident tables (and optionally metrics). It never drops the
keyspace and never touches the ``servers`` table.
"""

from __future__ import annotations

import argparse

from ..logging_setup import setup_logging
from . import repo

_RESET_TABLES = (
    "faults",
    "incidents_by_id",
    "open_incidents",
    "incidents_by_day",
    "incident_events",
    "actions_by_incident",
)
_METRICS_TABLE = "metrics_by_server_day"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m opsagent.db.reset",
        description="Truncate demo data (never servers or the keyspace).",
    )
    parser.add_argument("--yes", action="store_true", help="actually truncate the tables")
    parser.add_argument("--all", action="store_true", help="also truncate metrics_by_server_day")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    args = _parse_args(argv)
    tables = list(_RESET_TABLES)
    if args.all:
        tables.append(_METRICS_TABLE)

    if not args.yes:
        print("Refusing to truncate without --yes. Would truncate:")
        for table in tables:
            print(f"  opsagent.{table}")
        print("The servers table and the keyspace are never touched.")
        print("Re-run with --yes to apply.")
        return 1

    repo.truncate_tables(tables)
    for table in tables:
        print(f"truncated opsagent.{table}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
