"""Ship re-negotiation behaviour: move to a berth that became free earlier than the booked slot.

Kept apart from ``ship.py`` so the ShipAgent class stays small. The mixin only
uses the ship's own beliefs and the messages it receives: an idle berth
broadcasts ``berth_available``, and the ship decides locally whether to run a
fresh Contract-Net round while still holding its current reservation.
"""

from __future__ import annotations

from typing import Any

from portswarm.messaging.acl import Message, Performative
from portswarm.messaging.contract_net import score_berth_proposal
from portswarm.ontology.port_ontology import (
    AcceptProposalContent,
    RejectProposalContent,
    ShipState,
)


class ShipRebidMixin:
    """Contract-Net re-bidding for ships that already hold a berth reservation.

    Demonstrates negotiation that continues after a deal: a ship keeps its slot
    unless another berth offers a clearly better one, and it releases the old
    slot with a CANCEL message once the new berth confirms.
    """

    def _init_rebid(self) -> None:
        self._rebidding: bool = False
        self._last_rebid_step: int = -(10**9)
        self._available_berths: dict[str, int] = {}
        self._slot_cranes: int = 1
        self._pending_cranes: int = 1
        self._slot_berth_length: float | None = None
        self._pending_berth_length: float | None = None
        self._subscribed: bool = False
        self._slot_slipped: bool = False

    def _subscribe_availability(self, on: bool) -> None:
        """FIPA SUBSCRIBE to berth availability while waiting; CANCEL it once berthing."""
        cfg = self.model.config
        directory = self.beliefs.get("berth_directory") or []
        if not cfg.rebid_enabled or on == self._subscribed or not directory:
            return
        self._subscribed = on
        for berth_id in directory:
            self.send(
                receiver=berth_id,
                performative=Performative.SUBSCRIBE if on else Performative.CANCEL,
                content={
                    "kind": "availability_subscribe" if on else "availability_unsubscribe",
                    "ship_id": self.name,
                    "length_m": self.length_m,
                    "draft_m": self.draft_m,
                },
                conversation_id=f"sub-{self.name}",
            )

    def _handle_slot_update(self, msg: Message) -> None:
        """Our berth pushed the slot back (the ship before us is overrunning)."""
        if msg.content.get("berth_id") != self.berth_id:
            return
        new_start = int(msg.content["start_step"])
        if self.slot_start is not None and new_start > self.slot_start:
            self._slot_slipped = True
        self.slot_start = new_start
        self.slot_finish = int(msg.content["finish_step"])

    def _note_berth_available(self, msg: Message) -> None:
        c = msg.content
        berth_id = str(c.get("berth_id", msg.sender))
        if berth_id == self.berth_id:
            return
        if float(c.get("length_m", 0.0)) < self.length_m or float(c.get("depth_m", 0.0)) < self.draft_m:
            return
        self._available_berths[berth_id] = self.current_step

    def _should_rebid(self) -> bool:
        cfg = self.model.config
        if not cfg.rebid_enabled or self._rebidding:
            return False
        if self._active_cnp is not None and not self._active_cnp.confirmed:
            return False
        if self.berth_id is None or self.slot_start is None:
            return False
        if self.state not in (ShipState.AT_SEA, ShipState.ANCHORAGE):
            return False
        if self._pending_swap_offer is not None:
            return False
        if self.current_step - self._last_rebid_step < cfg.rebid_cooldown_steps:
            return False
        earliest_useful = max(self.current_step, self.eta_step)
        if self.slot_start - earliest_useful <= cfg.rebid_min_gain_steps:
            return False
        fresh = any(self.current_step - seen <= 1 for seen in self._available_berths.values())
        return fresh or self._slot_slipped

    def _end_rebid(self) -> None:
        self._active_cnp = None
        self._rebidding = False
        self._last_rebid_step = self.current_step
        self._available_berths.clear()
        self._slot_slipped = False

    def _evaluate_rebid(self) -> None:
        cnp = self._active_cnp
        if cnp is None:
            return
        w = self.model.config.utility_weights

        def utility(start: int, finish: int, cranes: int, berth_length_m: float | None = None) -> float:
            slack = 0.0 if berth_length_m is None else berth_length_m - self.length_m
            return score_berth_proposal(
                start_step=start,
                finish_step=finish,
                eta_step=self.eta_step,
                deadline_step=self.departure_deadline,
                expected_cranes=cranes,
                w1_wait=w.w1_wait,
                w2_late=w.w2_late,
                w3_cranes=w.w3_cranes,
                fit_slack_m=slack,
                w4_fit=w.w4_fit,
            )

        current = utility(
            int(self.slot_start or 0), int(self.slot_finish or 0), self._slot_cranes, self._slot_berth_length
        )
        options: list[dict[str, Any]] = [
            {
                "berth_id": self.berth_id,
                "start_step": self.slot_start,
                "finish_step": self.slot_finish,
                "cranes": self._slot_cranes,
                "utility": round(current, 3),
                "current": True,
            }
        ]
        scored: list[tuple[float, Message, dict[str, Any]]] = []
        for prop in cnp.proposals:
            c = prop.content
            opt = {
                "berth_id": str(c["berth_id"]),
                "start_step": int(c["start_step"]),
                "finish_step": int(c["finish_step"]),
                "cranes": int(c["expected_cranes"]),
            }
            util = utility(opt["start_step"], opt["finish_step"], opt["cranes"], c.get("berth_length_m"))
            opt["utility"] = round(util, 3)
            options.append(opt)
            scored.append((util, prop, opt))
        scored.sort(key=lambda item: (-item[0], str(item[1].sender)))

        gain = w.w1_wait * self.model.config.rebid_min_gain_steps
        to_reject = scored
        if scored and scored[0][0] > current + gain:
            _, best_msg, best_opt = scored[0]
            to_reject = scored[1:]
            self.record_decision(
                decision_type="berth_rebid",
                options=options,
                chosen=best_msg.sender,
                reason="another berth freed up and offers a clearly earlier slot",
            )
            cnp.awaiting_confirm_from = best_msg.sender
            self._pending_cranes = int(best_opt["cranes"])
            self._pending_berth_length = best_msg.content.get("berth_length_m")
            self.send(
                receiver=best_msg.sender,
                performative=Performative.ACCEPT_PROPOSAL,
                content=AcceptProposalContent(
                    ship_id=self.name,
                    berth_id=best_msg.sender,
                    start_step=best_opt["start_step"],
                    finish_step=best_opt["finish_step"],
                    priority=self.priority,
                    eta_step=self.eta_step,
                ).model_dump(),
                conversation_id=cnp.conversation_id,
            )
        else:
            if scored:
                self.record_decision(
                    decision_type="berth_rebid",
                    options=options,
                    chosen=self.berth_id,
                    reason="current slot is still the best option",
                )
            self._end_rebid()

        for _, other, _ in to_reject:
            self.send(
                receiver=other.sender,
                performative=Performative.REJECT_PROPOSAL,
                content=RejectProposalContent(ship_id=self.name, berth_id=other.sender).model_dump(),
                conversation_id=cnp.conversation_id,
            )

    def _finish_rebid(self, msg: Message) -> None:
        """New berth confirmed: release the old slot (or the new one if already berthing)."""
        new_berth = str(msg.content["berth_id"])
        if self.state not in (ShipState.AT_SEA, ShipState.ANCHORAGE) or new_berth == self.berth_id:
            self._send_cancel(new_berth, "already_committed")
        else:
            old_berth = self.berth_id
            if old_berth is not None:
                self._send_cancel(old_berth, f"moved_to_{new_berth}")
            self.berth_id = new_berth
            self.slot_start = int(msg.content["start_step"])
            self.slot_finish = int(msg.content["finish_step"])
            self._slot_cranes = self._pending_cranes
            self._slot_berth_length = self._pending_berth_length
            self.beliefs["chosen_berth"] = new_berth
            self.beliefs["berth_ready"] = False
            self.model.berth_switch_count += 1
        self._end_rebid()

    def _send_cancel(self, berth_id: str, reason: str) -> None:
        self.send(
            receiver=berth_id,
            performative=Performative.CANCEL,
            content={
                "kind": "cancel_reservation",
                "ship_id": self.name,
                "berth_id": berth_id,
                "reason": reason,
            },
            conversation_id=f"cancel-{self.name}-{berth_id}-{self.current_step}",
        )
