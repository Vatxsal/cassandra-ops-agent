"""Agent CLI: investigate, worker, pending, approve, reject, show."""

from __future__ import annotations

import argparse
import json
from uuid import UUID

from cassandra.util import datetime_from_uuid1

from ..db import repo
from ..db.models import Incident, IncidentStatus
from ..logging_setup import setup_logging
from .approvals import ApprovalError, approve_action, list_pending_approvals, reject_action
from .llm import Message, ToolSpec, get_llm_client
from .loop import run_investigation
from .worker import run_worker


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m opsagent.agent",
        description="Run the on-call agent against incidents.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    investigate = sub.add_parser("investigate", help="investigate one incident")
    group = investigate.add_mutually_exclusive_group(required=True)
    group.add_argument("--incident", type=UUID, help="incident UUID")
    group.add_argument("--latest", action="store_true", help="oldest incident whose status is open")

    sub.add_parser("worker", help="run the background worker")
    sub.add_parser("pending", help="list pending approvals")
    sub.add_parser("llm-check", help="send a small request to the configured LLM")

    approve = sub.add_parser("approve", help="approve a pending action")
    approve.add_argument("--incident", type=UUID, required=True)
    approve.add_argument("--action", type=UUID, required=True)
    approve.add_argument("--user", default="cli-user")

    reject = sub.add_parser("reject", help="reject a pending action")
    reject.add_argument("--incident", type=UUID, required=True)
    reject.add_argument("--action", type=UUID, required=True)
    reject.add_argument("--user", default="cli-user")
    reject.add_argument("--reason", default="")

    show = sub.add_parser("show", help="show an incident, its actions and timeline")
    show.add_argument("--incident", type=UUID, required=True)

    return parser


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    return _build_parser().parse_args(argv)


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


def _print_timeline(incident_id: UUID) -> None:
    print("Timeline:")
    for event in repo.list_events(incident_id):
        when = datetime_from_uuid1(event.ts).isoformat()
        print(
            f"{when}  {event.actor.value:<9} {event.event_type.value:<20} {_preview(event.payload)}"
        )


def _cmd_investigate(args: argparse.Namespace) -> int:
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
    print(f"Outcome: {result.outcome}")
    _print_timeline(incident_id)
    return 0


def _cmd_pending() -> int:
    rows = list_pending_approvals()
    if not rows:
        print("No pending approvals.")
        return 0
    print(
        f"{'incident':<36} {'action':<36} {'server':<10} {'type':<12} "
        f"{'action_name':<22} {'risk':<7} reason"
    )
    for row in rows:
        print(
            f"{row.incident_id!s:<36} {row.action_id!s:<36} "
            f"{row.server_id:<10} {row.incident_type:<12} {row.action_name:<22} "
            f"{row.risk:<7} {row.reason}"
        )
    return 0


def _cmd_approve(args: argparse.Namespace) -> int:
    try:
        action = approve_action(args.incident, args.action, args.user)
    except ApprovalError as exc:
        print(f"Approval failed: {exc}")
        return 1
    print(f"Approved {action.action_name} ({action.action_id}) by {action.approved_by}")
    return 0


def _cmd_reject(args: argparse.Namespace) -> int:
    try:
        action = reject_action(args.incident, args.action, args.user, args.reason)
    except ApprovalError as exc:
        print(f"Rejection failed: {exc}")
        return 1
    print(f"Rejected {action.action_name} ({action.action_id}) by {action.approved_by}")
    return 0


def _cmd_llm_check() -> int:
    tools = [
        ToolSpec(
            name="echo",
            description="Echo the provided text back.",
            parameters={
                "type": "object",
                "properties": {"text": {"type": "string"}},
                "required": ["text"],
                "additionalProperties": False,
            },
        )
    ]
    messages = [
        Message(role="system", content="You are a test"),
        Message(role="user", content="Call the echo tool with text=hello"),
    ]

    try:
        client = get_llm_client()
        response = client.generate(messages, tools)
    except Exception as exc:  # noqa: BLE001 - CLI must show a short message
        text = str(exc).strip()
        summary = text.splitlines()[0] if text else type(exc).__name__
        print(f"LLM check failed: {summary[:240]}")
        return 1

    print(f"Model: {getattr(client, 'model', 'mock')}")
    print(f"Location: {getattr(client, 'location', '-')}")
    if response.tool_calls:
        call = response.tool_calls[0]
        print(f"Tool call: {call.name}({json.dumps(call.args, default=str)})")
    else:
        print("Tool call: none")
    usage = getattr(client, "last_usage", None)
    if usage:
        print(f"Tokens: input={usage.get('input')} output={usage.get('output')}")
    else:
        print("Tokens: n/a")
    if response.text:
        print(f"Text: {response.text[:200]}")
    return 0


def _cmd_show(args: argparse.Namespace) -> int:
    incident = repo.get_incident(args.incident)
    if incident is None:
        print(f"Incident not found: {args.incident}")
        return 1
    print(f"Incident: {incident.incident_id}")
    print(f"Server: {incident.server_id}")
    print(f"Type: {incident.incident_type.value}  Severity: {incident.severity.value}")
    print(f"Status: {incident.status.value}")
    print(f"Diagnosis: {incident.diagnosis}")
    print(f"Resolution: {incident.resolution_summary}")
    print("Actions:")
    for action in repo.list_actions(args.incident):
        print(
            f"  {action.action_id}  {action.action_name:<22} risk={action.risk.value:<6} "
            f"status={action.status.value:<16} approved_by={action.approved_by} "
            f"result={action.result}"
        )
    _print_timeline(args.incident)
    return 0


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    args = _parse_args(argv)
    if args.command == "worker":
        run_worker()
        return 0
    if args.command == "pending":
        return _cmd_pending()
    if args.command == "approve":
        return _cmd_approve(args)
    if args.command == "reject":
        return _cmd_reject(args)
    if args.command == "show":
        return _cmd_show(args)
    if args.command == "llm-check":
        return _cmd_llm_check()
    return _cmd_investigate(args)


if __name__ == "__main__":
    raise SystemExit(main())
