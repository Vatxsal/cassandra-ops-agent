"""Agent CLI: ``python -m opsagent.agent investigate [--incident UUID | --latest]``."""

from __future__ import annotations

import argparse
import json
from uuid import UUID

from cassandra.util import datetime_from_uuid1

from ..db import repo
from ..db.models import Incident, IncidentStatus
from .loop import run_investigation


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m opsagent.agent",
        description="Run the on-call agent against one incident.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    investigate = sub.add_parser("investigate", help="investigate one incident")
    group = investigate.add_mutually_exclusive_group(required=True)
    group.add_argument("--incident", type=UUID, help="incident UUID")
    group.add_argument("--latest", action="store_true", help="oldest incident whose status is open")
    return parser.parse_args(argv)


def _latest_open_incident() -> Incident | None:
    for incident in repo.list_open_incidents():
        if incident.status == IncidentStatus.OPEN:
            return incident
    return None


def _preview(payload: dict | None) -> str:
    if not payload:
        return ""
    text = json.dumps(payload, default=str)
    return text if len(text) <= 80 else text[:77] + "..."


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    incident_id = args.incident
    if args.latest:
        incident = _latest_open_incident()
        if incident is None:
            print("No open incident found.")
            return 1
        incident_id = incident.incident_id

    result = run_investigation(incident_id)
    print(f"Incident: {incident_id}")
    if result.finished:
        print(f"Investigation finished in {result.steps} step(s).")
    else:
        print(f"Investigation stopped at the step limit after {result.steps} step(s).")
    print(f"Diagnosis: {result.diagnosis}")
    print("Timeline:")
    for event in repo.list_events(incident_id):
        when = datetime_from_uuid1(event.ts).isoformat()
        print(
            f"{when}  {event.actor.value:<9} {event.event_type.value:<20} {_preview(event.payload)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
