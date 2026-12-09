"""Centralised First-Come-First-Served (FCFS) baseline coordinator."""

from __future__ import annotations

from typing import TYPE_CHECKING

from portswarm.messaging.blackboard import CraneJobQueue
from portswarm.ontology.port_ontology import CraneStatus, ShipState

if TYPE_CHECKING:
    from portswarm.model import PortModel


class CentralCoordinator:
    """Centralised FCFS scheduler (non-agent baseline).

    Sees the entire port state each step. Assigns ships in arrival order to the
    first compatible free berth. Cranes are statically partitioned across berths
    at startup and never rebalanced after failures or workload shifts.
    """

    def __init__(self, model: PortModel) -> None:
        self.model = model
        self.queue: list[str] = []
        self._crane_move_acc: dict[str, float] = {cid: 0.0 for cid in model.crane_agents}
        self._crane_jobs: dict[str, CraneJobQueue] = {cid: CraneJobQueue() for cid in model.crane_agents}

        # Static crane-to-berth assignment: split evenly across berths, never rebalanced
        berth_list = sorted(model.berth_agents.values(), key=lambda b: b.x)
        crane_list = sorted(model.crane_agents.values(), key=lambda c: c.position)
        self.berth_cranes: dict[str, list[str]] = {b.name: [] for b in berth_list}
        for crane in crane_list:
            b_idx = min(len(berth_list) - 1, crane.home_berth_x)
            berth_id = berth_list[b_idx].name
            self.berth_cranes[berth_id].append(crane.name)
            crane.assigned_berth = berth_id
            crane.beliefs["assigned_berth"] = berth_id

    def step(self) -> None:
        step_num = self.model.current_step
        storm = self.model.weather.storm

        # 1. Update ship sea -> anchorage arrivals & build FCFS queue
        for ship in sorted(self.model.ship_agents.values(), key=lambda s: (s.eta_step, s.name)):
            if ship.state == ShipState.AT_SEA and step_num >= ship.eta_step:
                ship.state = ShipState.ANCHORAGE
                ship.beliefs["state"] = ship.state.value
                if ship.name not in self.queue:
                    self.queue.append(ship.name)
            elif ship.state == ShipState.DEPARTING:
                ship.state = ShipState.DEPARTED
                ship.beliefs["state"] = ship.state.value
            elif ship.state == ShipState.BERTHING:
                ship.state = ShipState.BERTHED
                ship.beliefs["state"] = ship.state.value
                ship.berthed_step = step_num
                if ship.berth_id:
                    berth = self.model.berth_agents[ship.berth_id]
                    berth.beliefs["active_ship_id"] = ship.name

        # 2. Assign queued ships in arrival order to the first compatible free berth
        remaining_queue: list[str] = []
        for ship_id in self.queue:
            ship = self.model.ship_agents[ship_id]
            if ship.state != ShipState.ANCHORAGE:
                continue
            assigned = False
            for berth in sorted(self.model.berth_agents.values(), key=lambda b: b.x):
                if (
                    berth.beliefs["active_ship_id"] is None
                    and not any(
                        s.berth_id == berth.name and s.state == ShipState.BERTHING
                        for s in self.model.ship_agents.values()
                    )
                    and ship.length_m <= berth.length_m
                    and ship.draft_m <= berth.depth_m
                ):
                    ship.berth_id = berth.name
                    ship.slot_start = step_num
                    ship.beliefs["chosen_berth"] = berth.name
                    ship.state = ShipState.BERTHING
                    ship.beliefs["state"] = ship.state.value
                    assigned = True
                    break
            if not assigned:
                remaining_queue.append(ship_id)
        self.queue = remaining_queue

        # 3. Static crane execution (no rebalancing if a crane fails)
        for berth_id, crane_ids in self.berth_cranes.items():
            berth = self.model.berth_agents[berth_id]
            active_ship_id = berth.beliefs["active_ship_id"]
            active_ship = self.model.ship_agents.get(active_ship_id) if active_ship_id else None

            # Respect ship max_cranes cap
            usable_limit = active_ship.max_cranes if active_ship else 0
            active_count = 0

            for cid in crane_ids:
                crane = self.model.crane_agents[cid]
                if crane.status == CraneStatus.FAILED:
                    crane.repair_remaining -= 1
                    if crane.repair_remaining <= 0:
                        crane.status = CraneStatus.STOPPED_WEATHER if storm else CraneStatus.IDLE
                        crane.beliefs["status"] = crane.status.value
                    continue

                crane.available_steps += 1
                if storm:
                    crane.status = CraneStatus.STOPPED_WEATHER
                    crane.beliefs["status"] = crane.status.value
                    continue

                if active_ship is not None and active_ship.state == ShipState.BERTHED and active_count < usable_limit:
                    active_count += 1
                    crane.assigned_ship = active_ship.name
                    crane.beliefs["assigned_ship"] = active_ship.name
                    if self.model.config.trucks.enabled and self.model.blackboard is not None:
                        self._fcfs_crane_with_blackboard(crane, berth_id, active_ship)
                    else:
                        crane.status = CraneStatus.WORKING
                        crane.working_steps += 1
                        rate = crane.moves_per_hour / self.model.config.steps_per_hour
                        self._crane_move_acc[cid] += rate
                        done = int(self._crane_move_acc[cid])
                        if done > 0:
                            self._crane_move_acc[cid] -= done
                            active_ship.receive_moves(done)
                    crane.beliefs["status"] = crane.status.value
                else:
                    self._crane_jobs[cid].reset(self.model.blackboard)
                    crane.assigned_ship = None
                    crane.beliefs["assigned_ship"] = None
                    crane.status = CraneStatus.IDLE
                    crane.beliefs["status"] = crane.status.value

        # 4. Depart ships with 0 moves left
        for ship in self.model.ship_agents.values():
            if ship.state == ShipState.BERTHED and ship.moves_left <= 0:
                ship.departed_step = step_num
                ship.state = ShipState.DEPARTING
                ship.beliefs["state"] = ship.state.value
                if ship.berth_id:
                    berth = self.model.berth_agents[ship.berth_id]
                    berth.beliefs["active_ship_id"] = None

    def _fcfs_crane_with_blackboard(self, crane, berth_id: str, active_ship) -> None:
        handed = self._crane_jobs[crane.name].step(
            self.model.blackboard,
            crane_id=crane.name,
            berth_id=berth_id,
            ship_id=active_ship.name,
            pickup_x=self.model.normalized_rail_x(crane.position),
            step=self.model.current_step,
            rate_per_step=crane.moves_per_hour / self.model.config.steps_per_hour,
            max_open=self.model.config.trucks.max_open_jobs_per_crane,
        )
        if handed > 0:
            crane.status = CraneStatus.WORKING
            crane.working_steps += 1
            active_ship.receive_moves(handed)
        else:
            crane.status = CraneStatus.WAITING_FOR_TRUCK
            crane.waiting_truck_steps += 1
