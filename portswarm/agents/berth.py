"""Berth resource agent: manages local reservation timeline and crane requests."""

from __future__ import annotations

import math
from typing import Any

from portswarm.agents.base import PortAgent
from portswarm.agents.berth_timeline import BerthTimelineMixin
from portswarm.config import BerthConfig
from portswarm.messaging.acl import Message, Performative
from portswarm.ontology.port_ontology import (
    AgentRole,
    AgentType,
    BerthConfirmContent,
    BerthFailureContent,
    BerthProposeContent,
    BerthRefuseContent,
    CraneAcceptContent,
    CraneRejectContent,
    CraneReleaseContent,
    CraneRequestContent,
)


class BerthAgent(BerthTimelineMixin, PortAgent):
    """Resource agent representing a single container quay berth.

    Demonstrates local resource management, Contract-Net bidding over a local
    reservation timeline, conflict detection with Port Authority tie-breaking,
    and autonomous crane recruitment.
    """

    def __init__(self, model, spec: BerthConfig) -> None:
        super().__init__(
            model=model,
            name=spec.id,
            role=AgentRole.RESOURCE,
            agent_type=AgentType.GOAL_BASED,
            goal="Maximise berth utilisation and avoid idle gaps without double-booking.",
        )
        self.x: int = spec.x
        self.length_m: float = spec.length_m
        self.depth_m: float = spec.depth_m
        self.beliefs["reservations"] = []  # list of reservation dicts
        self.beliefs["active_ship_id"] = None
        self.beliefs["assigned_cranes"] = []
        self.beliefs["crane_slots"] = {}  # crane_id -> rail position this berth assigned it
        self.beliefs["active_ship_max_cranes"] = 0
        self.beliefs["active_ship_priority"] = 1
        self.beliefs["active_ship_moves_left"] = 0
        self.beliefs["storm"] = False

        self._pending_accepts: list[Message] = []
        self._waiting_tie_break: dict[str, list[Message]] = {}
        self._crane_proposals: list[Message] = []
        self._crane_request_pending: bool = False
        self._notified_ready_ship: str | None = None
        self._init_timeline()

    @property
    def reservations(self) -> list[dict[str, Any]]:
        return self.beliefs["reservations"]

    @property
    def active_ship_id(self) -> str | None:
        return self.beliefs["active_ship_id"]

    @property
    def assigned_cranes(self) -> list[str]:
        return self.beliefs["assigned_cranes"]

    def _avg_crane_moves_per_step(self) -> float:
        cranes = self.model.config.cranes
        avg_mph = sum(c.moves_per_hour for c in cranes) / max(1, len(cranes))
        return avg_mph / self.model.config.steps_per_hour

    def _earliest_free_window(
        self, earliest_start: int, duration_steps: int
    ) -> tuple[int, dict[str, Any] | None]:
        """Find the earliest non-overlapping [start, start + duration] on timeline."""
        ordered = sorted(self.reservations, key=lambda r: r["start_step"])
        candidate = earliest_start
        blocker: dict[str, Any] | None = None
        for res in ordered:
            if candidate + duration_steps <= res["start_step"]:
                break
            if candidate < res["finish_step"]:
                if blocker is None and res.get("status") == "reserved":
                    blocker = res
                candidate = max(candidate, int(res["finish_step"]))
        return candidate, blocker

    def _window_overlaps(self, start_a: int, finish_a: int, start_b: int, finish_b: int) -> bool:
        return start_a < finish_b and start_b < finish_a

    def _is_window_free(self, start_step: int, finish_step: int) -> bool:
        return all(
            not self._window_overlaps(start_step, finish_step, r["start_step"], r["finish_step"])
            for r in self.reservations
        )

    def process_inbox(self, messages: list[Message]) -> None:
        self._pending_accepts.clear()
        self._crane_proposals.clear()

        for msg in messages:
            kind = msg.content.get("kind", "")
            if msg.performative == Performative.CFP and kind == "berth_cfp":
                self._handle_cfp(msg)
            elif msg.performative == Performative.ACCEPT_PROPOSAL and kind == "accept_proposal":
                self._pending_accepts.append(msg)
            elif msg.performative == Performative.REJECT_PROPOSAL:
                pass
            elif msg.performative == Performative.INFORM and kind == "tie_break":
                self._handle_tie_break_result(msg)
            elif msg.performative == Performative.CANCEL and kind == "cancel_reservation":
                self._handle_cancel(msg)
            elif (msg.performative == Performative.SUBSCRIBE and kind == "availability_subscribe") or (
                msg.performative == Performative.CANCEL and kind == "availability_unsubscribe"
            ):
                self._handle_subscription(msg)
            elif msg.performative == Performative.INFORM and kind == "swap_commit":
                self._handle_swap_commit(msg)
            elif msg.performative == Performative.INFORM and kind == "ship_berthed":
                self._handle_ship_berthed(msg)
            elif msg.performative == Performative.INFORM and kind == "ship_departed":
                self._handle_ship_departed(msg)
            elif msg.performative == Performative.PROPOSE and kind == "crane_propose":
                self._crane_proposals.append(msg)
            elif msg.performative == Performative.FAILURE and kind == "crane_failure":
                self._handle_crane_failure(msg)
            elif msg.performative == Performative.INFORM and kind == "weather_inform":
                self.beliefs["storm"] = bool(msg.content.get("storm", False))

    def _handle_cfp(self, msg: Message) -> None:
        c = msg.content
        ship_id = str(c["ship_id"])
        length_m = float(c["length_m"])
        draft_m = float(c["draft_m"])
        moves = int(c["moves"])
        eta_step = int(c["eta_step"])
        relaxed_deadline = int(c["relaxed_deadline_step"])
        max_cranes = int(c["max_cranes"])
        min_cranes = int(c.get("min_cranes", 1))
        rel_round = int(c.get("relaxation_round", 0))

        if length_m > self.length_m:
            self.send(
                receiver=msg.sender,
                performative=Performative.REFUSE,
                content=BerthRefuseContent(
                    berth_id=self.name,
                    ship_id=ship_id,
                    reason="length_exceeded",
                    relaxation_round=rel_round,
                ).model_dump(),
                conversation_id=msg.conversation_id,
            )
            return

        if draft_m > self.depth_m:
            self.send(
                receiver=msg.sender,
                performative=Performative.REFUSE,
                content=BerthRefuseContent(
                    berth_id=self.name,
                    ship_id=ship_id,
                    reason="depth_exceeded",
                    relaxation_round=rel_round,
                ).model_dump(),
                conversation_id=msg.conversation_id,
            )
            return

        default_cranes = max(1, min(max_cranes, self.model.config.rail_positions_per_berth + (1 if max_cranes >= 3 else 0)))
        if rel_round > 0:
            expected_cranes = max(min_cranes, min(default_cranes, max_cranes))
        else:
            expected_cranes = default_cranes

        effective = self._effective_cranes(expected_cranes)
        expected_cranes = max(1, round(effective))
        rate = effective * self._avg_crane_moves_per_step()
        duration = max(2, math.ceil(moves / max(0.1, rate)))
        earliest = max(self.current_step + 1, eta_step)
        start_step, blocker = self._earliest_free_window(earliest, duration)
        finish_step = start_step + duration

        if finish_step > relaxed_deadline:
            self.send(
                receiver=msg.sender,
                performative=Performative.REFUSE,
                content=BerthRefuseContent(
                    berth_id=self.name,
                    ship_id=ship_id,
                    reason="cannot_meet_deadline",
                    relaxation_round=rel_round,
                ).model_dump(),
                conversation_id=msg.conversation_id,
            )
            return

        payload = BerthProposeContent(
            berth_id=self.name,
            ship_id=ship_id,
            start_step=start_step,
            finish_step=finish_step,
            expected_cranes=expected_cranes,
            relaxation_round=rel_round,
        ).model_dump()
        payload["berth_length_m"] = self.length_m
        if blocker is not None:
            payload["blocking_ship_id"] = blocker["ship_id"]
            payload["blocking_start_step"] = blocker["start_step"]
            payload["blocking_finish_step"] = blocker["finish_step"]
            payload["blocking_priority"] = blocker.get("priority", 1)

        self.send(
            receiver=msg.sender,
            performative=Performative.PROPOSE,
            content=payload,
            conversation_id=msg.conversation_id,
        )

    def _resolve_pending_accepts(self) -> None:
        if not self._pending_accepts:
            return
        if len(self._pending_accepts) == 1:
            msg = self._pending_accepts[0]
            self._confirm_or_fail_accept(msg)
            return

        # Multiple accepts arrived in the same step: check for overlaps
        # Group conflicting accepts and ask Port Authority to break ties
        remaining = list(self._pending_accepts)
        conflicting: list[Message] = []
        non_conflicting: list[Message] = []
        for i, m in enumerate(remaining):
            overlaps = any(
                i != j
                and self._window_overlaps(
                    int(m.content["start_step"]),
                    int(m.content["finish_step"]),
                    int(other.content["start_step"]),
                    int(other.content["finish_step"]),
                )
                for j, other in enumerate(remaining)
            )
            if overlaps:
                conflicting.append(m)
            else:
                non_conflicting.append(m)

        for msg in non_conflicting:
            self._confirm_or_fail_accept(msg)

        if conflicting:
            conv_id = f"tie-{self.name}-{self.current_step}"
            self._waiting_tie_break[conv_id] = conflicting
            candidates = [
                {
                    "ship_id": str(m.content["ship_id"]),
                    "priority": int(m.content.get("priority", 1)),
                    "eta_step": int(m.content.get("eta_step", 0)),
                }
                for m in conflicting
            ]
            self.send(
                receiver="port-authority",
                performative=Performative.REQUEST,
                content={
                    "kind": "tie_break_request",
                    "berth_id": self.name,
                    "candidates": candidates,
                },
                conversation_id=conv_id,
            )

    def _confirm_or_fail_accept(self, msg: Message) -> None:
        c = msg.content
        ship_id = str(c["ship_id"])
        start_step = int(c["start_step"])
        finish_step = int(c["finish_step"])
        duration = max(1, finish_step - start_step)

        if self._is_window_free(start_step, finish_step):
            actual_start, actual_finish = start_step, finish_step
        else:
            # Check if we can confirm slightly later without double-booking? No: send FAILURE
            # so Contract-Net re-bids cleanly as specified in CLAUDE.md!
            self.send(
                receiver=msg.sender,
                performative=Performative.FAILURE,
                content=BerthFailureContent(
                    berth_id=self.name,
                    ship_id=ship_id,
                    reason="slot_already_booked",
                ).model_dump(),
                conversation_id=msg.conversation_id,
            )
            return

        self.reservations.append(
            {
                "ship_id": ship_id,
                "start_step": actual_start,
                "finish_step": actual_finish,
                "duration": duration,
                "priority": int(c.get("priority", 1)),
                "eta_step": int(c.get("eta_step", 0)),
                "status": "reserved",
                "informed_start": actual_start,
            }
        )
        self.send(
            receiver=msg.sender,
            performative=Performative.INFORM,
            content=BerthConfirmContent(
                berth_id=self.name,
                ship_id=ship_id,
                start_step=actual_start,
                finish_step=actual_finish,
            ).model_dump(),
            conversation_id=msg.conversation_id,
        )

    def _handle_tie_break_result(self, msg: Message) -> None:
        pending = self._waiting_tie_break.pop(msg.conversation_id, [])
        if not pending:
            return
        winner_id = str(msg.content.get("winner_ship_id", ""))
        for acc in pending:
            if str(acc.content["ship_id"]) == winner_id:
                self._confirm_or_fail_accept(acc)
            else:
                self.send(
                    receiver=acc.sender,
                    performative=Performative.FAILURE,
                    content=BerthFailureContent(
                        berth_id=self.name,
                        ship_id=str(acc.content["ship_id"]),
                        reason="lost_tie_break",
                    ).model_dump(),
                    conversation_id=acc.conversation_id,
                )

    def _handle_swap_commit(self, msg: Message) -> None:
        c = msg.content
        old_ship = str(c["old_ship_id"])
        new_ship = str(c["new_ship_id"])
        new_priority = int(c.get("new_priority", 1))
        new_eta = int(c.get("new_eta_step", 0))
        new_start = int(c["start_step"])
        new_finish = int(c["finish_step"])
        for res in self.reservations:
            if res["ship_id"] == old_ship:
                res["ship_id"] = new_ship
                res["priority"] = new_priority
                res["eta_step"] = new_eta
                res["start_step"] = new_start
                res["finish_step"] = new_finish
                res["informed_start"] = new_start
                break

    def _handle_ship_berthed(self, msg: Message) -> None:
        ship_id = str(msg.content["ship_id"])
        self.beliefs["active_ship_id"] = ship_id
        self.beliefs["active_ship_max_cranes"] = int(msg.content.get("max_cranes", 2))
        self.beliefs["active_ship_priority"] = int(msg.content.get("priority", 1))
        self.beliefs["active_ship_moves_left"] = int(msg.content.get("moves_left", 0))
        for res in self.reservations:
            if res["ship_id"] == ship_id:
                res["status"] = "berthed"
                res["actual_start_step"] = self.current_step
                break
        self._crane_request_pending = True

    def _handle_ship_departed(self, msg: Message) -> None:
        ship_id = str(msg.content["ship_id"])
        if self.beliefs["active_ship_id"] == ship_id:
            self._learn_from_departure()
            self.beliefs["active_ship_id"] = None
            self.beliefs["active_ship_max_cranes"] = 0
            self.beliefs["active_ship_moves_left"] = 0
        self.beliefs["reservations"] = [
            r for r in self.reservations if r["ship_id"] != ship_id
        ]
        # Release all assigned cranes
        for crane_id in list(self.assigned_cranes):
            self.send(
                receiver=crane_id,
                performative=Performative.INFORM,
                content=CraneReleaseContent(
                    berth_id=self.name,
                    crane_id=crane_id,
                    ship_id=ship_id,
                ).model_dump(),
                conversation_id=f"release-{self.name}-{crane_id}-{self.current_step}",
            )
        self.assigned_cranes.clear()
        self.beliefs["crane_slots"].clear()
        self._crane_request_pending = False
        if self._notified_ready_ship == ship_id:
            self._notified_ready_ship = None

    def _handle_crane_failure(self, msg: Message) -> None:
        crane_id = str(msg.content.get("crane_id", msg.sender))
        if crane_id in self.assigned_cranes:
            self.assigned_cranes.remove(crane_id)
        self.beliefs["crane_slots"].pop(crane_id, None)
        if self.active_ship_id is not None:
            self._crane_request_pending = True

    def _handle_crane_proposals(self) -> None:
        if not self._crane_proposals:
            return
        from portswarm.agents.crane import CraneAgent  # local import avoids circularity

        needed = max(0, int(self.beliefs["active_ship_max_cranes"]) - len(self.assigned_cranes))
        if needed <= 0 or self.active_ship_id is None:
            for p in self._crane_proposals:
                self.send(
                    receiver=p.sender,
                    performative=Performative.REJECT_PROPOSAL,
                    content=CraneRejectContent(berth_id=self.name, crane_id=p.sender).model_dump(),
                    conversation_id=p.conversation_id,
                )
            return

        ranked = sorted(
            self._crane_proposals,
            key=lambda m: (int(m.content.get("distance", 999)), m.sender),
        )
        accepted_ids: list[str] = []
        options_log: list[dict[str, Any]] = []
        pos_per_berth = self.model.config.rail_positions_per_berth
        base_pos = self.x * pos_per_berth
        # Only the berth's own record of the slots it handed out (no peeking at crane state)
        taken_positions: set[int] = {
            int(pos) for c_id, pos in self.beliefs["crane_slots"].items() if c_id in self.assigned_cranes
        }

        for prop in ranked:
            c_id = prop.sender
            dist = int(prop.content.get("distance", 999))
            proposed_pos = int(prop.content.get("current_position", base_pos))
            options_log.append({"crane_id": c_id, "distance": dist})
            if len(accepted_ids) < needed:
                target_pos = proposed_pos
                if target_pos in taken_positions:
                    # Try adjacent slot inside this berth
                    candidates = [
                        p
                        for p in range(base_pos, base_pos + pos_per_berth)
                        if p not in taken_positions
                    ]
                    if candidates:
                        target_pos = min(candidates, key=lambda p: abs(p - proposed_pos))
                if target_pos in taken_positions:
                    self.send(
                        receiver=c_id,
                        performative=Performative.REJECT_PROPOSAL,
                        content=CraneRejectContent(berth_id=self.name, crane_id=c_id).model_dump(),
                        conversation_id=prop.conversation_id,
                    )
                    continue
                taken_positions.add(target_pos)
                accepted_ids.append(c_id)
                self.assigned_cranes.append(c_id)
                self.beliefs["crane_slots"][c_id] = target_pos
                self.send(
                    receiver=c_id,
                    performative=Performative.ACCEPT_PROPOSAL,
                    content=CraneAcceptContent(
                        berth_id=self.name,
                        crane_id=c_id,
                        ship_id=self.active_ship_id,
                        target_position=target_pos,
                    ).model_dump(),
                    conversation_id=prop.conversation_id,
                )
            else:
                self.send(
                    receiver=c_id,
                    performative=Performative.REJECT_PROPOSAL,
                    content=CraneRejectContent(berth_id=self.name, crane_id=c_id).model_dump(),
                    conversation_id=prop.conversation_id,
                )

        if accepted_ids:
            self.record_decision(
                decision_type="crane_assignment",
                options=options_log,
                chosen=accepted_ids,
                reason="nearest reachable cranes within max_cranes",
            )

        if len(self.assigned_cranes) < int(self.beliefs["active_ship_max_cranes"]):
            # Still short on cranes; keep requesting if any idle crane exists
            _ = CraneAgent
            self._crane_request_pending = True
        else:
            self._crane_request_pending = False

    def act(self) -> None:
        self._track_service()
        self._resolve_pending_accepts()
        self._handle_crane_proposals()
        self._repack_timeline()

        if self.active_ship_id is None and self.reservations:
            self._pull_forward_arrived_ship()

        # Notify next reserved ship when berth is free and its window has arrived
        if self.active_ship_id is None and self.reservations:
            next_res = min(self.reservations, key=lambda r: r["start_step"])
            next_ship = str(next_res["ship_id"])
            if (
                next_res.get("status") == "reserved"
                and self.current_step + 1 >= int(next_res["start_step"])
                and self._notified_ready_ship != next_ship
            ):
                self._notified_ready_ship = next_ship
                self.send(
                    receiver=next_ship,
                    performative=Performative.INFORM,
                    content={
                        "kind": "berth_ready",
                        "berth_id": self.name,
                        "ship_id": next_ship,
                        "start_step": int(next_res["start_step"]),
                        "finish_step": int(next_res["finish_step"]),
                    },
                    conversation_id=f"ready-{self.name}-{next_ship}",
                )

        self._announce_if_idle()

        # Broadcast crane request if berthed ship needs more cranes
        if (
            self.active_ship_id is not None
            and getattr(self.model, "enable_cranes", True)
            and len(self.assigned_cranes) < int(self.beliefs["active_ship_max_cranes"])
            and not self.beliefs["storm"]
        ):
            from portswarm.agents.crane import CraneAgent

            has_cranes = bool(self.model.bus.agents_of_type(CraneAgent))
            if has_cranes and (self._crane_request_pending or self.current_step % 3 == 0):
                self._crane_request_pending = False
                needed = int(self.beliefs["active_ship_max_cranes"]) - len(self.assigned_cranes)
                self.broadcast(
                    performative=Performative.REQUEST,
                    content=CraneRequestContent(
                        berth_id=self.name,
                        berth_x=self.x,
                        ship_id=self.active_ship_id,
                        cranes_needed=needed,
                        max_cranes=int(self.beliefs["active_ship_max_cranes"]),
                        priority=int(self.beliefs["active_ship_priority"]),
                    ).model_dump(),
                    conversation_id=f"crane-need-{self.name}-{self.current_step}",
                    to_type=CraneAgent,
                )
