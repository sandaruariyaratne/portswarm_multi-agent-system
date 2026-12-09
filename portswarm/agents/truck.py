"""Phase 2 Truck resource agent: claims jobs from Blackboard and drives on congested quay road."""

from __future__ import annotations

from typing import Any

from portswarm.agents.base import PortAgent
from portswarm.environment.congestion import compute_speed_factor
from portswarm.messaging.acl import Performative
from portswarm.ontology.port_ontology import AgentRole, AgentType, TruckState


class TruckAgent(PortAgent):
    """Resource agent representing an internal terminal haulage truck.

    Demonstrates indirect blackboard coordination, model-based reflex action,
    road congestion effects ('More agents != better performance'), and loose
    coupling via dynamic joining and leaving.
    """

    def __init__(self, model, name: str, start_x: float = 0.0, joining: bool = False) -> None:
        super().__init__(
            model=model,
            name=name,
            role=AgentRole.RESOURCE,
            agent_type=AgentType.MODEL_BASED_REFLEX,
            goal="Minimise empty trips and container turnaround time via the blackboard.",
        )
        self.x: float = start_x
        self.target_x: float = start_x
        self.state: TruckState = TruckState.JOINING if joining else TruckState.IDLE
        self.current_job_id: str | None = None
        self.speed_factor: float = 1.0
        self.loaded: bool = False
        self._leave_requested: bool = False
        self._job_start_step: int | None = None
        self._wait_timer: int = 0

        self.empty_travel_steps: int = 0
        self.loaded_travel_steps: int = 0
        self.completed_turnaround_steps: list[int] = []

        self.beliefs["state"] = self.state.value
        self.beliefs["x"] = self.x
        self.beliefs["current_job_id"] = None

    @property
    def is_driving(self) -> bool:
        return self.state in (
            TruckState.TO_PICKUP,
            TruckState.LOADED,
            TruckState.RETURNING,
            TruckState.JOINING,
            TruckState.LEAVING,
        )

    def request_leave(self) -> None:
        """Ask the truck to finish its current job and leave the fleet cleanly."""
        self._leave_requested = True

    def _current_speed_factor(self) -> float:
        t_cfg = self.model.config.trucks
        # Perceive road density from the environment; never inspect other trucks
        return compute_speed_factor(
            active_trucks=self.model.road.active_trucks,
            road_capacity=t_cfg.road_capacity,
            alpha=t_cfg.alpha,
            beta=t_cfg.beta,
        )

    def _advance_toward(self, target: float) -> bool:
        """Move `x` toward `target` scaled by congestion speed_factor. Returns True if arrived."""
        t_cfg = self.model.config.trucks
        self.speed_factor = self._current_speed_factor()
        # Base full-quay crossing speed per step
        base_step_dist = (self.model.config.step_minutes / max(0.5, t_cfg.free_flow_minutes)) * 0.45
        step_dist = max(0.02, base_step_dist * self.speed_factor)
        diff = target - self.x
        if abs(diff) <= step_dist:
            self.x = target
            self.beliefs["x"] = round(self.x, 4)
            return True
        self.x += step_dist if diff > 0 else -step_dist
        self.beliefs["x"] = round(self.x, 4)
        return False

    def step(self) -> None:
        super().step()
        # Tell the road (environment) only about ourselves: on the road or not
        if not getattr(self, "_gone", False):
            self.model.road.report(self.name, self.is_driving)

    def act(self) -> None:
        if self.state == TruckState.JOINING:
            self.target_x = 0.2
            if self._advance_toward(0.2):
                self.state = TruckState.IDLE
                self.beliefs["state"] = self.state.value
            return

        if self.state == TruckState.LEAVING:
            self.target_x = 0.0
            if self._advance_toward(0.0):
                self.send(
                    receiver="port-authority",
                    performative=Performative.INFORM,
                    content={"kind": "deregister", "category": "truck"},
                    conversation_id=f"dereg-{self.name}-{self.current_step}",
                )
                self._gone = True
                self.model.deregister_truck_agent(self.name)
            return

        if self.state == TruckState.IDLE:
            if self._leave_requested:
                self.state = TruckState.LEAVING
                self.beliefs["state"] = self.state.value
                return
            self._try_claim_job()
            return

        bb = self.model.blackboard
        job = bb.get_job(self.current_job_id) if (bb and self.current_job_id) else None
        if job is None or (job.cancelled and not self.loaded):
            self.state = TruckState.IDLE
            self.current_job_id = None
            self.loaded = False
            self.beliefs["state"] = self.state.value
            return

        if self.state == TruckState.TO_PICKUP:
            self.empty_travel_steps += 1
            self.target_x = job.pickup_x
            if self._advance_toward(job.pickup_x):
                if bb.try_load(job.job_id, self.current_step):
                    # Crane free: the container goes straight onto the trailer
                    self.loaded = True
                    self.state = TruckState.LOADED
                    self.target_x = job.drop_x
                else:
                    self.state = TruckState.WAITING_AT_CRANE
                    self._wait_timer = 0
                self.beliefs["state"] = self.state.value
            return

        if self.state == TruckState.WAITING_AT_CRANE:
            self._wait_timer -= 1
            # The crane's spreader loads one truck per step; otherwise keep waiting.
            if self._wait_timer <= 0 and bb.try_load(job.job_id, self.current_step):
                self.loaded = True
                self.state = TruckState.LOADED
                self.target_x = job.drop_x
                self.beliefs["state"] = self.state.value
            return

        if self.state == TruckState.LOADED:
            self.loaded_travel_steps += 1
            self.target_x = job.drop_x
            if self._advance_toward(job.drop_x):
                self.state = TruckState.UNLOADING
                self._wait_timer = 1
                self.beliefs["state"] = self.state.value
            return

        if self.state == TruckState.UNLOADING:
            self._wait_timer -= 1
            if self._wait_timer <= 0:
                bb.complete_job(job.job_id, self.name, self.current_step)
                if self._job_start_step is not None:
                    self.completed_turnaround_steps.append(max(1, self.current_step - self._job_start_step))
                self.loaded = False
                self.current_job_id = None
                self.beliefs["current_job_id"] = None
                self.state = TruckState.LEAVING if self._leave_requested else TruckState.IDLE
                self.beliefs["state"] = self.state.value
                if self.state == TruckState.IDLE:
                    self._try_claim_job()  # read the blackboard again straight away
            return

    def _try_claim_job(self) -> None:
        bb = self.model.blackboard
        if bb is None:
            return
        open_jobs = bb.open_unclaimed_jobs()
        if not open_jobs:
            return

        options: list[dict[str, Any]] = []
        ranked = sorted(open_jobs, key=lambda j: (abs(j.pickup_x - self.x), j.posted_step, j.job_id))
        for j in ranked[:6]:
            options.append(
                {
                    "job_id": j.job_id,
                    "crane_id": j.crane_id,
                    "distance": round(abs(j.pickup_x - self.x), 3),
                }
            )

        best = ranked[0]
        if bb.claim_job(best.job_id, self.name, self.current_step):
            self.record_decision(
                decision_type="truck_job_choice",
                options=options,
                chosen=best.job_id,
                reason="nearest unclaimed job on blackboard",
            )
            self.current_job_id = best.job_id
            self._job_start_step = self.current_step
            self.target_x = best.pickup_x
            self.state = TruckState.TO_PICKUP
            self.beliefs["current_job_id"] = best.job_id
            self.beliefs["state"] = self.state.value
