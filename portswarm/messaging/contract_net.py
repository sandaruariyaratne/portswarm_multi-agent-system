"""Reusable Contract-Net Protocol (CNP) initiator helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from portswarm.messaging.acl import Message, Performative


@dataclass
class ContractNetRound:
    """Tracks a single Contract-Net CFP conversation initiated by an agent."""

    conversation_id: str
    started_step: int
    reply_by: int
    expected_responders: set[str]
    relaxation_round: int = 0
    proposals: list[Message] = field(default_factory=list)
    refusals: list[Message] = field(default_factory=list)
    awaiting_confirm_from: str | None = None
    confirmed: bool = False

    def record_reply(self, msg: Message) -> None:
        if msg.conversation_id != self.conversation_id:
            return
        if msg.performative == Performative.PROPOSE:
            self.proposals.append(msg)
        elif msg.performative == Performative.REFUSE:
            self.refusals.append(msg)

    def all_replied(self) -> bool:
        responded = {m.sender for m in self.proposals} | {m.sender for m in self.refusals}
        return self.expected_responders.issubset(responded)

    def is_ready_to_evaluate(self, current_step: int) -> bool:
        if self.awaiting_confirm_from is not None or self.confirmed:
            return False
        return current_step >= self.reply_by or self.all_replied()


def score_berth_proposal(
    start_step: int,
    finish_step: int,
    eta_step: int,
    deadline_step: int,
    expected_cranes: int,
    w1_wait: float,
    w2_late: float,
    w3_cranes: float,
    fit_slack_m: float = 0.0,
    w4_fit: float = 0.0,
) -> float:
    """Compute local Ship utility for a berth proposal (higher is better).

    ``fit_slack_m`` is how much longer the berth is than the ship; a small
    penalty on it makes ships prefer the tightest berth that fits (best fit).
    """
    wait_steps = max(0, start_step - eta_step)
    late_steps = max(0, finish_step - deadline_step)
    return float(
        -w1_wait * wait_steps
        - w2_late * late_steps
        + w3_cranes * expected_cranes
        - w4_fit * max(0.0, fit_slack_m) / 100.0
    )


def sort_tie_break_key(item: dict[str, Any]) -> tuple[int, int, str]:
    """Port Authority tie-break ordering: highest priority, earliest ETA, lowest ship ID."""
    return (-int(item.get("priority", 1)), int(item.get("eta_step", 0)), str(item.get("ship_id", "")))
