"""PortModel (Mesa 3 Model): orchestrates simulation steps, agents, RNG, and strategies."""

from __future__ import annotations

import logging
from typing import Any, Literal

import mesa

from portswarm.agents.berth import BerthAgent
from portswarm.agents.crane import CraneAgent
from portswarm.agents.port_authority import PortAuthorityAgent
from portswarm.agents.ship import ShipAgent
from portswarm.agents.truck import TruckAgent
from portswarm.baseline.fcfs import CentralCoordinator
from portswarm.config import ScenarioConfig
from portswarm.environment.congestion import RoadSensor
from portswarm.environment.events import EventManager
from portswarm.environment.generator import generate_ships
from portswarm.environment.yard import Yard
from portswarm.messaging.blackboard import Blackboard
from portswarm.messaging.bus import MessageBus
from portswarm.metrics.collectors import build_datacollector
from portswarm.ontology.port_ontology import ShipSpec, WeatherState

logger = logging.getLogger(__name__)


class PortModel(mesa.Model):
    """Mesa 3 simulation model for PortSwarm (supports 'mas' and 'fcfs' strategies)."""

    def __init__(
        self,
        config: ScenarioConfig | None = None,
        strategy: Literal["mas", "fcfs"] = "mas",
        seed: int | None = None,
        ships_override: list[ShipSpec] | None = None,
        enable_cranes: bool = True,
    ) -> None:
        self.config = config.model_copy(deep=True) if config else ScenarioConfig()
        actual_seed = seed if seed is not None else self.config.seed
        self.config.seed = actual_seed
        super().__init__(rng=actual_seed)

        self.strategy: Literal["mas", "fcfs"] = strategy
        self.enable_cranes = enable_cranes
        self.current_step: int = 0
        self.weather: WeatherState = WeatherState(wind_kmh=self.config.base_wind_kmh, storm=False)
        self.bus = MessageBus()

        # Emergence & step event tracking
        self.swap_count: int = 0
        self.crane_rebalance_count: int = 0
        self.berth_switch_count: int = 0
        self.busy_berth_steps: int = 0
        self.swap_events_this_step: list[dict[str, Any]] = []
        self.rebalance_events_this_step: list[dict[str, Any]] = []
        self.events_this_step: list[dict[str, Any]] = []
        self.decisions_this_step: list[dict[str, Any]] = []

        # Deterministic ship schedule shared across MAS and FCFS
        self.ship_specs: list[ShipSpec] = (
            list(ships_override)
            if ships_override is not None
            else generate_ships(self.config, self.rng)
        )
        self._next_ship_idx = len(self.ship_specs)

        # Create Port Authority, Berths, Ships (Cranes added in M3, Trucks in M8)
        self.port_authority = PortAuthorityAgent(self)
        self.berth_agents: dict[str, BerthAgent] = {}
        for b_cfg in self.config.berths:
            berth = BerthAgent(self, b_cfg)
            self.berth_agents[berth.name] = berth
            self.port_authority.register_directory("berth", berth.name)

        self.ship_agents: dict[str, ShipAgent] = {}
        for spec in self.ship_specs:
            self.add_ship_agent(spec)

        self.crane_agents: dict[str, CraneAgent] = {}
        self._rail_positions: list[int] = []
        if self.enable_cranes:
            ordered_cranes = sorted(self.config.cranes, key=lambda c: c.position)
            for idx, c_cfg in enumerate(ordered_cranes):
                crane = CraneAgent(self, c_cfg, rail_index=idx)
                self.crane_agents[crane.name] = crane
                self._rail_positions.append(c_cfg.position)
                self.port_authority.register_directory("crane", crane.name)

        self.truck_agents: dict[str, TruckAgent] = {}
        self._next_truck_idx: int = 0
        self.road = RoadSensor()
        self.yard: Yard | None = (
            Yard(
                num_blocks=self.config.trucks.yard_blocks,
                capacity_per_block=self.config.trucks.yard_block_capacity,
            )
            if self.config.trucks.enabled
            else None
        )
        self.blackboard: Blackboard | None = (
            Blackboard(
                bus=self.bus,
                yard=self.yard,
                stale_after_steps=self.config.trucks.stale_after_steps,
            )
            if self.config.trucks.enabled and self.yard is not None
            else None
        )
        if self.config.trucks.enabled:
            for idx in range(self.config.trucks.count):
                start_x = (idx % max(1, self.config.trucks.yard_blocks) + 0.5) / max(
                    1, self.config.trucks.yard_blocks
                )
                self._spawn_truck(start_x=round(start_x, 3), joining=False)

        self.coordinator: CentralCoordinator | None = (
            CentralCoordinator(self) if self.strategy == "fcfs" else None
        )
        self.event_manager = EventManager(self)
        self.datacollector = build_datacollector()

    @property
    def max_rail_position(self) -> int:
        return len(self.config.berths) * self.config.rail_positions_per_berth

    def get_rail_bounds(self, rail_index: int) -> tuple[int, int]:
        """Return (left_neighbour_pos, right_neighbour_pos) enforcing the no-passing rail rule."""
        left = self._rail_positions[rail_index - 1] if rail_index > 0 else -1
        right = (
            self._rail_positions[rail_index + 1]
            if rail_index + 1 < len(self._rail_positions)
            else self.max_rail_position
        )
        return left, right

    def update_rail_position(self, rail_index: int, new_pos: int) -> None:
        self._rail_positions[rail_index] = new_pos

    def normalized_rail_x(self, position: int) -> float:
        denom = max(1, self.max_rail_position - 1)
        return min(1.0, max(0.0, float(position) / float(denom)))

    def add_ship_agent(self, spec: ShipSpec) -> ShipAgent:
        ship = ShipAgent(self, spec)
        self.ship_agents[ship.name] = ship
        self.port_authority.register_directory("ship", ship.name)
        return ship

    def _spawn_truck(self, start_x: float = 0.0, joining: bool = True) -> TruckAgent:
        self._next_truck_idx += 1
        name = f"truck-{self._next_truck_idx:02d}"
        truck = TruckAgent(self, name=name, start_x=start_x, joining=joining)
        self.truck_agents[name] = truck
        self.port_authority.register_directory("truck", name)
        return truck

    def deregister_truck_agent(self, name: str) -> None:
        truck = self.truck_agents.pop(name, None)
        self.road.report(name, False)
        self.bus.unregister(name)
        self.port_authority.deregister_directory("truck", name)
        if truck is not None:
            truck.remove()

    def set_truck_count(self, target_count: int) -> None:
        """Dynamically add or remove trucks mid-run (Phase 2 loose coupling)."""
        if not self.config.trucks.enabled:
            return
        target = max(0, int(target_count))
        current_active = [t for t in self.truck_agents.values() if not t._leave_requested]
        diff = target - len(current_active)
        if diff > 0:
            for _ in range(diff):
                t = self._spawn_truck(start_x=0.0, joining=True)
                self.events_this_step.append({"type": "truck_join", "target": t.name})
        elif diff < 0:
            for t in current_active[target:]:
                t.request_leave()
                self.events_this_step.append({"type": "truck_leave", "target": t.name})

    @property
    def sim_time_str(self) -> str:
        total_minutes = self.current_step * self.config.step_minutes
        day = (total_minutes // (24 * 60)) + 1
        rem = total_minutes % (24 * 60)
        hour = rem // 60
        minute = rem % 60
        return f"Day {day} {hour:02d}:{minute:02d}"

    def step(self) -> None:
        self.current_step += 1
        self.events_this_step = []
        self.swap_events_this_step = []
        self.rebalance_events_this_step = []
        self.decisions_this_step = []

        # Deliver messages queued during previous step; road measures last step's traffic
        self.bus.deliver(self.current_step)
        self.road.tick()

        # Apply scheduled disruption events & truck fleet events
        self.event_manager.process_step(self.current_step)
        for tev in self.config.trucks.truck_events:
            if int(tev.get("step", -1)) == self.current_step:
                self.set_truck_count(int(tev.get("count", len(self.truck_agents))))

        if self.strategy == "mas":
            self.agents.shuffle_do("step")
        elif self.coordinator is not None:
            self.coordinator.step()
            for t in list(self.truck_agents.values()):
                t.step()

        if self.blackboard is not None:
            self.blackboard.tick(self.current_step)

        # Track busy berth-steps and drain per-step agent decisions
        for berth in self.berth_agents.values():
            if berth.active_ship_id is not None:
                self.busy_berth_steps += 1

        for agent in self.agents:
            if hasattr(agent, "drain_step_decisions"):
                for rec in agent.drain_step_decisions():
                    self.decisions_this_step.append(rec.model_dump())

        if self.datacollector is not None:
            self.datacollector.collect(self)

    def inject_event(
        self,
        event_type: str,
        target: str | None = None,
        repair_steps: int = 36,
        duration_steps: int = 72,
    ) -> dict[str, Any]:
        """Inject a disruption event dynamically during a live simulation."""
        return self.event_manager.inject_live(
            event_type=event_type,
            target=target,
            repair_steps=repair_steps,
            duration_steps=duration_steps,
        )

    def run_for(self, steps: int) -> None:
        for _ in range(steps):
            self.step()
