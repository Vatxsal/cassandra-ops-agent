"""Action policy: auto, needs approval, or reject (DESIGN section 8)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from ..db.models import ActionRecord, Risk
from .actions import ACTIONS

Outcome = Literal["auto", "needs_approval", "reject"]


class PolicyDecision(BaseModel):
    outcome: Outcome
    reason: str


def decide(
    action_name: str,
    server_env: str,
    previous_actions: list[ActionRecord],
    max_actions: int,
) -> PolicyDecision:
    """Decide whether an action may run automatically, needs approval, or is rejected."""
    action = ACTIONS.get(action_name)
    if action is None:
        return PolicyDecision(outcome="reject", reason=f"unknown action: {action_name}")

    if any(previous.action_name == action_name for previous in previous_actions):
        return PolicyDecision(outcome="reject", reason="already tried")

    if len(previous_actions) >= max_actions:
        return PolicyDecision(outcome="reject", reason="action limit reached")

    if action.risk == Risk.LOW.value:
        return PolicyDecision(outcome="auto", reason="low risk action runs automatically")

    if server_env == "prod":
        return PolicyDecision(
            outcome="needs_approval",
            reason="medium risk action requires human approval on prod",
        )

    return PolicyDecision(
        outcome="auto",
        reason="medium risk action runs automatically on non-prod",
    )
