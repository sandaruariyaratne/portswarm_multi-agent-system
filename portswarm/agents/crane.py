"""Quay Crane resource agent: rail movement (no-passing rule), handling, and self-organisation."""

from __future__ import annotations

from typing import Any

from portswarm.agents.base import PortAgent
from portswarm.config import CraneConfig
from portswarm.messaging.acl import Message, Performative
from portswarm.messaging.blackboard import CraneJobQueue
from portswarm.ontology.port_ontology import (
    AgentRole,
    AgentType,
    CraneFailureContent,
    CraneProposeContent,
    CraneStatus,
)


class CraneAgent(PortAgent):
    """Resource agent representing a rail-mounted ship-to-shore quay crane.

    Demonstrates physical rail constraints (no passing), autonomous bidding
    for crane requests, and self-organising rebalancing after failures.
    """

    def __init__(self, model, spec: CraneConfig, rail_index: int) -> None:
        super().__init__(
            model=model,
            name=spec.id,
            role=AgentRole.RESOURCE,
            agent_type=AgentType.MODEL_BASED_REFLEX,
            goal="Maximise container moves/hour and minimise idle time on the shared rail.",
        )
        self.rail_index: int = rail_index
        self.position: int = spec.position
        self.home_berth_x: int = spec.position // max(1, model.config.rail_positions_per_berth)
        self.moves_per_hour: float = spec.moves_per_hour
        self.status: CraneStatus = CraneStatus.IDLE

        self.assigned_berth: str | None = None
        self.assigned_ship: str | None = None
        self.target_position: int | None = None
        self.repair_remaining: int = 0

        self._move_acc: float = 0.0
        self._pending_requests: list[Message] = []
        self._jobs = CraneJobQueue()
        self._total_moves_done: int = 0
        self.working_steps: int = 0
        self.available_steps: int = 0
        self.waiting_truck_steps: int = 0

        self.beliefs["position"] = self.position
        self.beliefs["status"] = self.status.value
        self.beliefs["assigned_berth"] = None
        self.beliefs["assigned_ship"] = None
        self.beliefs["storm"] = False

    def _neighbour_bounds(self) -> tuple[int, int]:
        """Query the physical rail sensor for immediate left and right neighbour positions."""
        return self.model.get_rail_bounds(self.rail_index)

    def _reachable_target_for_berth(self, berth_x: int) -> int | None:
        """Compute the nearest valid rail position for `berth_x` respecting no-passing."""
        pos_per_berth = self.model.config.rail_positions_per_berth
        b_start = berth_x * pos_per_berth
        b_end = b_start + pos_per_berth - 1
        left_bound, right_bound = self._neighbour_bounds()

        low = max(b_start, left_bound + 1)
        high = min(b_end, right_bound - 1)
        if low > high:
            return None
        if low <= self.position <= high:
            return self.position
        return low if self.position < low else high

    def trigger_failure(self, repair_steps: int) -> None:
        """Inject a mechanical crane failure for `repair_steps`."""
        prev_berth = self.assigned_berth
        self.status = CraneStatus.FAILED
        self.repair_remaining = max(1, repair_steps)
        self.assigned_berth = None
        self.assigned_ship = None
        self.target_position = None
        self._jobs.reset(self.model.blackboard)
        self.beliefs["status"] = self.status.value
        self.beliefs["assigned_berth"] = None
        self.beliefs["assigned_ship"] = None

        if prev_berth is not None:
            self.send(
                receiver=prev_berth,
                performative=Performative.FAILURE,
                content=CraneFailureContent(
                    crane_id=self.name,
                    berth_id=prev_berth,
                    repair_steps=self.repair_remaining,
                ).model_dump(),
                conversation_id=f"crane-fail-{self.name}-{self.current_step}",
            )

    def process_inbox(self, messages: list[Message]) -> None:
        self._pending_requests.clear()
        for msg in messages:
            kind = msg.content.get("kind", "")
            if msg.performative == Performative.REQUEST and kind == "crane_request":
                self._pending_requests.append(msg)
            elif msg.performative == Performative.ACCEPT_PROPOSAL and kind == "crane_accept":
                self._handle_accept(msg)
            elif msg.performative == Performative.REJECT_PROPOSAL and kind == "crane_reject":
                pass
            elif msg.performative == Performative.INFORM and kind == "crane_release":
                if self.assigned_berth == msg.content.get("berth_id"):
                    self._release()
            elif msg.performative == Performative.INFORM and kind == "weather_inform":
                self.beliefs["storm"] = bool(msg.content.get("storm", False))

    def _handle_accept(self, msg: Message) -> None:
        if self.status == CraneStatus.FAILED:
            self.send(
                receiver=msg.sender,
                performative=Performative.FAILURE,
                content=CraneFailureContent(
                    crane_id=self.name,
                    berth_id=str(msg.content.get("berth_id", msg.sender)),
                    repair_steps=self.repair_remaining,
                ).model_dump(),
                conversation_id=msg.conversation_id,
            )
            return
        berth_id = str(msg.content["berth_id"])
        ship_id = str(msg.content["ship_id"])
        target_pos = int(msg.content["target_position"])

        # Clamp target_pos within physical rail bounds just in case
        left_b, right_b = self._neighbour_bounds()
        clamped = max(left_b + 1, min(right_b - 1, target_pos))

        self.assigned_berth = berth_id
        self.assigned_ship = ship_id
        self.target_position = clamped
        self.beliefs["assigned_berth"] = berth_id
        self.beliefs["assigned_ship"] = ship_id

        berth_x = clamped // max(1, self.model.config.rail_positions_per_berth)
        if berth_x != self.home_berth_x:
            self.model.crane_rebalance_count += 1
            self.model.rebalance_events_this_step.append(
                {
                    "crane_id": self.name,
                    "berth_id": berth_id,
                    "ship_id": ship_id,
                    "step": self.current_step,
                }
            )

        if self.position != self.target_position:
            self.status = CraneStatus.MOVING
        else:
            self.status = CraneStatus.WORKING
        self.beliefs["status"] = self.status.value

    def _release(self) -> None:
        self.assigned_berth = None
        self.assigned_ship = None
        self.target_position = None
        self._jobs.reset(self.model.blackboard)
        self._move_acc = 0.0
        if self.status != CraneStatus.FAILED:
            self.status = (
                CraneStatus.STOPPED_WEATHER if self.beliefs["storm"] else CraneStatus.IDLE
            )
        self.beliefs["assigned_berth"] = None
        self.beliefs["assigned_ship"] = None
        self.beliefs["status"] = self.status.value

    def act(self) -> None:
        # 1. Handle failure repair countdown
        if self.status == CraneStatus.FAILED:
            self.repair_remaining -= 1
            if self.repair_remaining <= 0:
                self.status = (
                    CraneStatus.STOPPED_WEATHER if self.beliefs["storm"] else CraneStatus.IDLE
                )
                self.beliefs["status"] = self.status.value
            return

        self.available_steps += 1

        # 2. Weather check
        if self.beliefs["storm"]:
            self.status = CraneStatus.STOPPED_WEATHER
            self.beliefs["status"] = self.status.value
            return
        elif self.status == CraneStatus.STOPPED_WEATHER:
            self.status = CraneStatus.WORKING if self.assigned_berth else CraneStatus.IDLE
            self.beliefs["status"] = self.status.value

        # 3. If idle, evaluate crane requests and propose to nearest reachable berth
        if self.assigned_berth is None and self._pending_requests:
            self._bid_on_crane_requests()
            return

        # 4. If moving along rail toward target_position
        if self.status == CraneStatus.MOVING and self.target_position is not None:
            self._move_step()
            return

        # 5. If assigned and at berth, perform container moves
        if self.assigned_berth is not None and self.assigned_ship is not None:
            self.status = CraneStatus.WORKING
            self._work_step()
            self.beliefs["status"] = self.status.value

    def _bid_on_crane_requests(self) -> None:
        options: list[dict[str, Any]] = []
        best_msg: Message | None = None
        best_dist = 10**9
        best_target: int | None = None

        for req in self._pending_requests:
            berth_x = int(req.content["berth_x"])
            target = self._reachable_target_for_berth(berth_x)
            if target is None:
                continue
            dist = abs(target - self.position)
            options.append(
                {
                    "berth_id": req.content["berth_id"],
                    "distance": dist,
                    "target_position": target,
                }
            )
            if dist < best_dist:
                best_dist = dist
                best_msg = req
                best_target = target

        if best_msg is not None and best_target is not None:
            self.record_decision(
                decision_type="crane_bid",
                options=options,
                chosen=best_msg.content["berth_id"],
                reason="nearest reachable berth on shared rail",
            )
            self.send(
                receiver=best_msg.sender,
                performative=Performative.PROPOSE,
                content=CraneProposeContent(
                    crane_id=self.name,
                    berth_id=str(best_msg.content["berth_id"]),
                    distance=best_dist,
                    current_position=best_target,
                ).model_dump(),
                conversation_id=best_msg.conversation_id,
            )

    def _move_step(self) -> None:
        if self.target_position is None:
            self.status = CraneStatus.IDLE
            return
        left_b, right_b = self._neighbour_bounds()
        step_dir = 1 if self.target_position > self.position else -1
        next_pos = self.position + step_dir
        if left_b < next_pos < right_b:
            self.position = next_pos
            self.model.update_rail_position(self.rail_index, self.position)
            self.beliefs["position"] = self.position
        if self.position == self.target_position or not (left_b < next_pos < right_b):
            self.status = CraneStatus.WORKING
            self.beliefs["status"] = self.status.value

    def _work_step(self) -> None:
        if self.assigned_ship is None:
            return
        # Phase 2 integration: if trucks & blackboard are enabled, require truck completion
        if self.model.config.trucks.enabled and self.model.blackboard is not None:
            self._work_step_with_blackboard()
            return

        # Phase 1: direct container handling
        rate_per_step = self.moves_per_hour / self.model.config.steps_per_hour
        self._move_acc += rate_per_step
        done = int(self._move_acc)
        if done > 0:
            self._move_acc -= done
            self._total_moves_done += done
            self.working_steps += 1
            self.send(
                receiver=self.assigned_ship,
                performative=Performative.INFORM,
                content={
                    "kind": "crane_moves",
                    "crane_id": self.name,
                    "ship_id": self.assigned_ship,
                    "moves": done,
                },
                conversation_id=f"work-{self.name}-{self.assigned_ship}",
            )
        else:
            self.working_steps += 1

    def _work_step_with_blackboard(self) -> None:
        """Phase 2: post container jobs to the blackboard; a move counts once a truck loads it."""
        bb = self.model.blackboard
        handed = self._jobs.step(
            bb,
            crane_id=self.name,
            berth_id=self.assigned_berth or "",
            ship_id=self.assigned_ship or "",
            pickup_x=self.model.normalized_rail_x(self.position),
            step=self.current_step,
            rate_per_step=self.moves_per_hour / self.model.config.steps_per_hour,
            max_open=self.model.config.trucks.max_open_jobs_per_crane,
        )
        if handed > 0:
            self._total_moves_done += handed
            self.working_steps += 1
            self.status = CraneStatus.WORKING
            self.send(
                receiver=self.assigned_ship or "",
                performative=Performative.INFORM,
                content={
                    "kind": "crane_moves",
                    "crane_id": self.name,
                    "ship_id": self.assigned_ship,
                    "moves": handed,
                },
                conversation_id=f"work-{self.name}-{self.assigned_ship}",
            )
        else:
            self.status = CraneStatus.WAITING_FOR_TRUCK
            self.waiting_truck_steps += 1
