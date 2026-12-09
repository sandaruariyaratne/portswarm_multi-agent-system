"""Ship request agent: Contract-Net berth negotiation, constraint relaxation, and slot swaps."""

from __future__ import annotations

from typing import Any

from portswarm.agents.base import PortAgent
from portswarm.agents.ship_rebid import ShipRebidMixin
from portswarm.messaging.acl import Message, Performative
from portswarm.messaging.contract_net import ContractNetRound, score_berth_proposal
from portswarm.ontology.port_ontology import (
    AcceptProposalContent,
    AgentRole,
    AgentType,
    BerthCFPContent,
    RejectProposalContent,
    ShipClass,
    ShipSpec,
    ShipState,
    ShipStatusContent,
    SwapRequestContent,
    SwapResponseContent,
)


class ShipAgent(ShipRebidMixin, PortAgent):
    """Request agent representing a container vessel calling at the port.

    Demonstrates utility-based autonomous decision making, Contract-Net Protocol
    bidding, negotiation by constraint relaxation, and emergent peer-to-peer
    slot-swap negotiation.
    """

    def __init__(self, model, spec: ShipSpec) -> None:
        super().__init__(
            model=model,
            name=spec.ship_id,
            role=AgentRole.REQUEST,
            agent_type=AgentType.UTILITY_BASED,
            goal="Berth early and complete container moves before departure_deadline.",
        )
        self.spec = spec
        self.ship_class: ShipClass = spec.ship_class
        self.length_m: float = spec.length_m
        self.draft_m: float = spec.draft_m
        self.moves_total: int = spec.moves
        self.moves_left: int = spec.moves
        self.max_cranes: int = spec.max_cranes
        self.priority: int = spec.priority
        self.eta_step: int = spec.eta_step
        self.departure_deadline: int = spec.departure_deadline
        self.announce_step: int = spec.announce_step

        self.state: ShipState = ShipState.AT_SEA
        self.berth_id: str | None = None
        self.slot_start: int | None = None
        self.slot_finish: int | None = None
        self.berthed_step: int | None = None
        self.departed_step: int | None = None
        self.relaxation_rounds_used: int = 0

        self.beliefs["state"] = self.state.value
        self.beliefs["eta_step"] = self.eta_step
        self.beliefs["deadline_step"] = self.departure_deadline
        self.beliefs["moves_left"] = self.moves_left
        self.beliefs["chosen_berth"] = None
        self.beliefs["storm"] = False
        self.beliefs["known_blockers"] = []  # ships holding earlier slots seen in PROPOSEs

        self._active_cnp: ContractNetRound | None = None
        self._relaxation_round: int = 0
        self._swap_attempted_with: set[str] = set()
        self._pending_swap_offer: dict[str, Any] | None = None
        self._berth_ready_delay: int = 0
        self._init_rebid()
        self.beliefs["berth_directory"] = None  # filled by the Port Authority's reply
        self._directory_requested: bool = False

    @property
    def late(self) -> bool:
        if self.departed_step is not None:
            return self.departed_step > self.departure_deadline
        return self.current_step > self.departure_deadline

    @property
    def at_risk(self) -> bool:
        if self.late or self.state == ShipState.DEPARTED:
            return False
        if self.slot_finish is not None and self.slot_finish > self.departure_deadline:
            return True
        remaining_margin = self.departure_deadline - self.current_step
        return remaining_margin <= max(6, self.moves_left // 4)

    def apply_eta_delay(self, delay_steps: int) -> None:
        """Delay ETA for a ship still at sea (e.g., storm event)."""
        if self.state == ShipState.AT_SEA:
            self.eta_step += delay_steps
            self.beliefs["eta_step"] = self.eta_step
            if self.slot_start is not None and self.slot_start < self.eta_step:
                self.slot_start = self.eta_step

    def receive_moves(self, moves_done: int) -> int:
        """Apply completed container moves from an assigned crane."""
        actual = min(self.moves_left, max(0, moves_done))
        self.moves_left -= actual
        self.beliefs["moves_left"] = self.moves_left
        return actual

    def process_inbox(self, messages: list[Message]) -> None:
        for msg in messages:
            kind = msg.content.get("kind", "")
            if msg.performative == Performative.INFORM and kind == "directory":
                if msg.content.get("category") == "berth":
                    self.beliefs["berth_directory"] = list(msg.content.get("agents", []))
                continue
            if msg.performative in (Performative.PROPOSE, Performative.REFUSE) and kind in (
                "berth_propose",
                "berth_refuse",
            ):
                if self._active_cnp is not None:
                    self._active_cnp.record_reply(msg)
                if kind == "berth_propose" and "blocking_ship_id" in msg.content:
                    self.beliefs["known_blockers"].append(
                        {
                            "berth_id": msg.content["berth_id"],
                            "ship_id": msg.content["blocking_ship_id"],
                            "start_step": msg.content["blocking_start_step"],
                            "finish_step": msg.content["blocking_finish_step"],
                            "priority": msg.content.get("blocking_priority", 1),
                        }
                    )
            elif msg.performative == Performative.INFORM and kind == "berth_confirm":
                self._handle_berth_confirm(msg)
            elif msg.performative == Performative.FAILURE and kind == "berth_failure":
                self._handle_berth_failure(msg)
            elif msg.performative == Performative.REQUEST and kind == "swap_request":
                self._handle_swap_request(msg)
            elif msg.performative in (Performative.AGREE, Performative.REFUSE) and kind == "swap_response":
                self._handle_swap_response(msg)
            elif msg.performative == Performative.INFORM and kind == "berth_ready":
                if msg.content.get("berth_id") == self.berth_id:
                    self.beliefs["berth_ready"] = True
                    if "start_step" in msg.content:
                        self.slot_start = int(msg.content["start_step"])
                        self.slot_finish = int(msg.content["finish_step"])
            elif msg.performative == Performative.INFORM and kind == "berth_available":
                self._note_berth_available(msg)
            elif msg.performative == Performative.INFORM and kind == "slot_update":
                self._handle_slot_update(msg)
            elif msg.performative == Performative.INFORM and kind == "crane_moves":
                if self.state == ShipState.BERTHED:
                    self.receive_moves(int(msg.content.get("moves", 0)))
            elif msg.performative == Performative.INFORM and kind == "weather_inform":
                self.beliefs["storm"] = bool(msg.content.get("storm", False))

    def _handle_berth_confirm(self, msg: Message) -> None:
        if self._rebidding:
            self._finish_rebid(msg)
            return
        c = msg.content
        self._slot_cranes = self._pending_cranes
        self._slot_berth_length = self._pending_berth_length
        self._subscribe_availability(True)
        self.berth_id = str(c["berth_id"])
        self.slot_start = int(c["start_step"])
        self.slot_finish = int(c["finish_step"])
        self.beliefs["chosen_berth"] = self.berth_id
        if self._active_cnp is not None:
            self._active_cnp.confirmed = True
            self._active_cnp.awaiting_confirm_from = None

    def _handle_berth_failure(self, msg: Message) -> None:
        if self._rebidding:
            # The better slot went to someone else; keep the reservation we hold.
            self._end_rebid()
            return
        # Slot was taken concurrently; restart Contract-Net
        self._active_cnp = None
        self.berth_id = None
        self.slot_start = None
        self.slot_finish = None
        self.beliefs["chosen_berth"] = None
        self.beliefs["berth_ready"] = False

    def _handle_swap_request(self, msg: Message) -> None:
        c = msg.content
        requester = str(c["requester_id"])
        berth_id = str(c["berth_id"])
        offered_start = int(c["offered_start_step"])
        offered_finish = int(c["offered_finish_step"])
        req_start = int(c["requested_start_step"])
        req_finish = int(c["requested_finish_step"])

        can_swap = (
            self.state in (ShipState.AT_SEA, ShipState.ANCHORAGE)
            and self.berth_id == berth_id
            and self.slot_start == req_start
            and self.slot_finish == req_finish
            and self.eta_step <= offered_start
            and offered_finish <= self.departure_deadline
        )
        reason = "deadline still satisfied after swap" if can_swap else "swap would violate deadline or state"
        self.record_decision(
            decision_type="slot_swap_response",
            options=[
                {"action": "agree", "new_finish": offered_finish, "deadline": self.departure_deadline},
                {"action": "refuse", "current_finish": self.slot_finish},
            ],
            chosen="agree" if can_swap else "refuse",
            reason=reason,
        )

        if can_swap:
            old_start, old_finish = self.slot_start, self.slot_finish
            self.slot_start = offered_start
            self.slot_finish = offered_finish
            self.send(
                receiver=berth_id,
                performative=Performative.INFORM,
                content={
                    "kind": "swap_commit",
                    "old_ship_id": requester,
                    "new_ship_id": self.name,
                    "new_priority": self.priority,
                    "new_eta_step": self.eta_step,
                    "start_step": offered_start,
                    "finish_step": offered_finish,
                },
                conversation_id=msg.conversation_id,
            )
            self.send(
                receiver=requester,
                performative=Performative.AGREE,
                content=SwapResponseContent(
                    responder_id=self.name,
                    requester_id=requester,
                    accepted=True,
                    reason=reason,
                ).model_dump()
                | {"old_start": old_start, "old_finish": old_finish, "berth_id": berth_id},
                conversation_id=msg.conversation_id,
            )
        else:
            self.send(
                receiver=requester,
                performative=Performative.REFUSE,
                content=SwapResponseContent(
                    responder_id=self.name,
                    requester_id=requester,
                    accepted=False,
                    reason=reason,
                ).model_dump(),
                conversation_id=msg.conversation_id,
            )

    def _handle_swap_response(self, msg: Message) -> None:
        self._pending_swap_offer = None
        if msg.performative == Performative.AGREE and msg.content.get("accepted"):
            berth_id = str(msg.content["berth_id"])
            old_start = int(msg.content["old_start"])
            old_finish = int(msg.content["old_finish"])
            self.berth_id = berth_id
            self.slot_start = old_start
            self.slot_finish = old_finish
            self.beliefs["chosen_berth"] = berth_id
            self.send(
                receiver=berth_id,
                performative=Performative.INFORM,
                content={
                    "kind": "swap_commit",
                    "old_ship_id": msg.sender,
                    "new_ship_id": self.name,
                    "new_priority": self.priority,
                    "new_eta_step": self.eta_step,
                    "start_step": old_start,
                    "finish_step": old_finish,
                },
                conversation_id=msg.conversation_id,
            )
            self.model.swap_count += 1
            self.model.swap_events_this_step.append(
                {"ship_a": self.name, "ship_b": msg.sender, "berth_id": berth_id, "step": self.current_step}
            )

    def act(self) -> None:
        # 1. Update sea -> anchorage arrival state
        if self.state == ShipState.AT_SEA and self.current_step >= self.eta_step:
            self.state = ShipState.ANCHORAGE
            self.beliefs["state"] = self.state.value

        # 2. Departing transition (1 step animation before departed)
        if self.state == ShipState.DEPARTING:
            self.state = ShipState.DEPARTED
            self.beliefs["state"] = self.state.value
            return

        if self.state == ShipState.DEPARTED:
            return

        # 3. Berthed handling check
        if self.state == ShipState.BERTHING:
            self.state = ShipState.BERTHED
            self.beliefs["state"] = self.state.value
            self.berthed_step = self.current_step
            self.send(
                receiver=self.berth_id or "",
                performative=Performative.INFORM,
                content=ShipStatusContent(
                    kind="ship_berthed",
                    ship_id=self.name,
                    berth_id=self.berth_id or "",
                    step=self.current_step,
                ).model_dump()
                | {
                    "max_cranes": self.max_cranes,
                    "priority": self.priority,
                    "moves_left": self.moves_left,
                },
                conversation_id=f"berth-arr-{self.name}",
            )
            return

        if self.state == ShipState.BERTHED:
            if self.moves_left <= 0:
                self.departed_step = self.current_step
                self.state = ShipState.DEPARTING
                self.beliefs["state"] = self.state.value
                payload = ShipStatusContent(
                    kind="ship_departed",
                    ship_id=self.name,
                    berth_id=self.berth_id or "",
                    step=self.current_step,
                    late=self.late,
                    moves_completed=self.moves_total,
                ).model_dump()
                if self.berth_id:
                    self.send(
                        receiver=self.berth_id,
                        performative=Performative.INFORM,
                        content=payload,
                        conversation_id=f"depart-{self.name}",
                    )
                self.send(
                    receiver="port-authority",
                    performative=Performative.INFORM,
                    content=payload,
                    conversation_id=f"depart-pa-{self.name}",
                )
            return

        # 4a. Ask the directory facilitator which berths exist (once, by message)
        if self.beliefs["berth_directory"] is None and not self._directory_requested:
            self._directory_requested = True
            self.send(
                receiver="port-authority",
                performative=Performative.REQUEST,
                content={"kind": "directory_lookup", "category": "berth"},
                conversation_id=f"dir-{self.name}",
            )

        # 4. Contract-Net berth allocation while at_sea or in anchorage
        if self.berth_id is None and self.current_step >= self.announce_step:
            if self._active_cnp is None:
                self._start_cnp_round()
            elif self._active_cnp.is_ready_to_evaluate(self.current_step):
                self._evaluate_cnp_round()
            return

        # 4b. Re-negotiation: an idle berth announced it is free well before our slot
        if self._rebidding and self._active_cnp is not None:
            if self._active_cnp.is_ready_to_evaluate(self.current_step):
                self._evaluate_rebid()
        elif self._should_rebid():
            self._start_cnp_round(rebid=True)

        # 5. Optional emergent slot-swap negotiation for high-priority delayed ships
        if (
            not self._rebidding
            and self.model.config.swap_enabled
            and self.berth_id is not None
            and self.slot_start is not None
            and self.slot_finish is not None
            and self.priority >= 2
            and self.state in (ShipState.AT_SEA, ShipState.ANCHORAGE)
            and self._pending_swap_offer is None
            and self.slot_start > self.eta_step + 2
        ):
            self._maybe_propose_swap()

        # 6. Move from anchorage to berth when berth signals ready and ship has arrived
        if (
            self.berth_id is not None
            and self.slot_start is not None
            and self.state == ShipState.ANCHORAGE
            and self.current_step >= self.slot_start
            and self.beliefs.get("berth_ready", False)
        ):
            self.state = ShipState.BERTHING
            self.beliefs["state"] = self.state.value
            self._subscribe_availability(False)

    def _start_cnp_round(self, rebid: bool = False) -> None:
        directory = self.beliefs["berth_directory"] or []
        berth_ids = [b for b in directory if not (rebid and b == self.berth_id)]
        if not berth_ids:
            return
        max_rounds = self.model.config.max_relaxation_rounds
        if rebid:
            # Only interested in slots that finish no later than what we already hold
            relaxed_deadline = max(self.departure_deadline, int(self.slot_finish or 0))
            min_cranes = min(2, self.max_cranes)
        elif self._relaxation_round == 0:
            relaxed_deadline = self.departure_deadline
            min_cranes = min(2, self.max_cranes)
        elif self._relaxation_round < max_rounds:
            extra_steps = self.model.config.hours_to_steps(6.0 * self._relaxation_round)
            relaxed_deadline = self.departure_deadline + extra_steps
            min_cranes = 1
        else:
            # Final fallback relaxation: accept any feasible window even if late
            relaxed_deadline = self.departure_deadline + 1_000_000
            min_cranes = 1

        reply_by = self.current_step + self.model.config.cfp_reply_window_steps
        round_no = 0 if rebid else self._relaxation_round
        conv_id = f"{'rebid' if rebid else 'cnp'}-{self.name}-r{round_no}-{self.current_step}"
        self._rebidding = rebid
        self._active_cnp = ContractNetRound(
            conversation_id=conv_id,
            started_step=self.current_step,
            reply_by=reply_by,
            expected_responders=set(berth_ids),
            relaxation_round=round_no,
        )
        content = BerthCFPContent(
            ship_id=self.name,
            length_m=self.length_m,
            draft_m=self.draft_m,
            moves=self.moves_total,
            eta_step=self.eta_step,
            deadline_step=self.departure_deadline,
            priority=self.priority,
            max_cranes=self.max_cranes,
            min_cranes=min_cranes,
            relaxation_round=round_no,
            relaxed_deadline_step=relaxed_deadline,
        ).model_dump()

        for b_id in berth_ids:
            self.send(
                receiver=b_id,
                performative=Performative.CFP,
                content=content,
                conversation_id=conv_id,
                reply_by=reply_by,
            )

    def _evaluate_cnp_round(self) -> None:
        cnp = self._active_cnp
        if cnp is None:
            return
        proposals = cnp.proposals
        if not proposals:
            # Trigger constraint relaxation!
            max_rounds = self.model.config.max_relaxation_rounds
            next_round = min(max_rounds, self._relaxation_round + 1)
            self.record_decision(
                decision_type="constraint_relaxation",
                options=[
                    {
                        "round": self._relaxation_round,
                        "refusals": [r.content.get("reason", "") for r in cnp.refusals],
                    }
                ],
                chosen=f"relax_round_{next_round}",
                reason="no berth proposal met current deadline constraint",
            )
            self._relaxation_round = next_round
            self.relaxation_rounds_used = max(self.relaxation_rounds_used, next_round)
            self._active_cnp = None
            self._start_cnp_round()
            return

        w = self.model.config.utility_weights
        scored: list[tuple[float, Message, dict[str, Any]]] = []
        for prop in proposals:
            c = prop.content
            util = score_berth_proposal(
                start_step=int(c["start_step"]),
                finish_step=int(c["finish_step"]),
                eta_step=self.eta_step,
                deadline_step=self.departure_deadline,
                expected_cranes=int(c["expected_cranes"]),
                w1_wait=w.w1_wait,
                w2_late=w.w2_late,
                w3_cranes=w.w3_cranes,
                fit_slack_m=float(c.get("berth_length_m", self.length_m)) - self.length_m,
                w4_fit=w.w4_fit,
            )
            option = {
                "berth_id": str(c["berth_id"]),
                "start_step": int(c["start_step"]),
                "finish_step": int(c["finish_step"]),
                "cranes": int(c["expected_cranes"]),
                "utility": round(util, 3),
            }
            scored.append((util, prop, option))

        scored.sort(key=lambda item: (-item[0], str(item[1].sender)))
        best_util, best_msg, best_opt = scored[0]
        best_berth = best_msg.sender
        reason = (
            "earliest finish before deadline"
            if best_opt["finish_step"] <= self.departure_deadline
            else "highest utility after deadline relaxation"
        )
        self.record_decision(
            decision_type="berth_choice",
            options=[opt for _, _, opt in scored],
            chosen=best_berth,
            reason=reason,
        )

        cnp.awaiting_confirm_from = best_berth
        self._pending_cranes = int(best_opt["cranes"])
        self._pending_berth_length = best_msg.content.get("berth_length_m")
        self.send(
            receiver=best_berth,
            performative=Performative.ACCEPT_PROPOSAL,
            content=AcceptProposalContent(
                ship_id=self.name,
                berth_id=best_berth,
                start_step=best_opt["start_step"],
                finish_step=best_opt["finish_step"],
                priority=self.priority,
                eta_step=self.eta_step,
            ).model_dump(),
            conversation_id=cnp.conversation_id,
        )
        for _, other_msg, _ in scored[1:]:
            self.send(
                receiver=other_msg.sender,
                performative=Performative.REJECT_PROPOSAL,
                content=RejectProposalContent(
                    ship_id=self.name,
                    berth_id=other_msg.sender,
                ).model_dump(),
                conversation_id=cnp.conversation_id,
            )

    def _maybe_propose_swap(self) -> None:
        blockers: list[dict[str, Any]] = self.beliefs.get("known_blockers", [])
        for blk in blockers:
            target = str(blk["ship_id"])
            if target == self.name or target in self._swap_attempted_with:
                continue
            if blk["berth_id"] != self.berth_id:
                continue
            if int(blk["start_step"]) >= (self.slot_start or 0):
                continue
            if int(blk["start_step"]) < self.eta_step:
                continue
            self._swap_attempted_with.add(target)
            self._pending_swap_offer = blk
            self.send(
                receiver=target,
                performative=Performative.REQUEST,
                content=SwapRequestContent(
                    requester_id=self.name,
                    target_ship_id=target,
                    berth_id=str(blk["berth_id"]),
                    offered_start_step=int(self.slot_start or 0),
                    offered_finish_step=int(self.slot_finish or 0),
                    requested_start_step=int(blk["start_step"]),
                    requested_finish_step=int(blk["finish_step"]),
                    requester_priority=self.priority,
                ).model_dump(),
                conversation_id=f"swap-{self.name}-{target}-{self.current_step}",
            )
            break
