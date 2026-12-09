"""Disruption event scheduler and live event injector for PortModel."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from portswarm.config import DisruptionEventConfig
from portswarm.environment.generator import make_unexpected_ship
from portswarm.ontology.port_ontology import CraneStatus, ShipState

if TYPE_CHECKING:
    from portswarm.model import PortModel

logger = logging.getLogger(__name__)


class EventManager:
    """Applies scheduled and live-injected disruptions identically across MAS and FCFS."""

    def __init__(self, model: PortModel) -> None:
        self.model = model
        self._scheduled: dict[int, list[DisruptionEventConfig]] = {}
        for ev in model.config.events:
            self._scheduled.setdefault(ev.step, []).append(ev)
        self._storm_end_step: int | None = None

    def process_step(self, step: int) -> None:
        # Check if an active storm ends at this step
        if self._storm_end_step is not None and step >= self._storm_end_step:
            self._storm_end_step = None
            self.model.weather.storm = False
            self.model.weather.wind_kmh = self.model.config.base_wind_kmh
            self.model.events_this_step.append({"type": "storm_end", "target": "port"})

        # Trigger scheduled events for this step
        for ev in self._scheduled.get(step, []):
            self.apply_event(ev)

    def inject_live(
        self,
        event_type: str,
        target: str | None = None,
        repair_steps: int = 36,
        duration_steps: int = 72,
    ) -> dict[str, Any]:
        """Inject a disruption immediately during a live simulation."""
        ev = DisruptionEventConfig(
            type=event_type,  # type: ignore[arg-type]
            step=self.model.current_step,
            crane_id=target,
            repair_steps=repair_steps,
            duration_steps=duration_steps,
        )
        return self.apply_event(ev)

    def apply_event(self, ev: DisruptionEventConfig) -> dict[str, Any]:
        if ev.type == "crane_failure":
            return self._apply_crane_failure(ev)
        if ev.type == "storm":
            return self._apply_storm(ev)
        if ev.type == "unexpected_arrival":
            return self._apply_unexpected_arrival(ev)
        return {"type": ev.type, "target": ""}

    def _apply_crane_failure(self, ev: DisruptionEventConfig) -> dict[str, Any]:
        crane = None
        if ev.crane_id and ev.crane_id in self.model.crane_agents:
            crane = self.model.crane_agents[ev.crane_id]
        else:
            working = [
                c
                for c in self.model.crane_agents.values()
                if c.status in (CraneStatus.WORKING, CraneStatus.IDLE, CraneStatus.MOVING)
            ]
            if working:
                idx = int(self.model.rng.integers(0, len(working)))
                crane = working[idx]

        if crane is None:
            return {"type": "crane_failure", "target": "none"}

        crane.trigger_failure(ev.repair_steps)
        rec = {
            "type": "crane_failure",
            "target": crane.name,
            "repair_steps": ev.repair_steps,
        }
        self.model.events_this_step.append(rec)
        logger.info("Disruption crane_failure on %s at step %d", crane.name, self.model.current_step)
        return rec

    def _apply_storm(self, ev: DisruptionEventConfig) -> dict[str, Any]:
        self.model.weather.wind_kmh = max(
            ev.wind_kmh, self.model.config.storm_wind_threshold_kmh + 5.0
        )
        self.model.weather.storm = True
        self._storm_end_step = self.model.current_step + ev.duration_steps

        # Delay ships currently at sea
        delayed_ships: list[str] = []
        for ship in self.model.ship_agents.values():
            if ship.state == ShipState.AT_SEA and ev.eta_delay_steps > 0:
                ship.apply_eta_delay(ev.eta_delay_steps)
                delayed_ships.append(ship.name)

        rec = {
            "type": "storm",
            "target": "port",
            "duration_steps": ev.duration_steps,
            "wind_kmh": self.model.weather.wind_kmh,
            "delayed_ships": delayed_ships,
        }
        self.model.events_this_step.append(rec)
        logger.info(
            "Disruption storm at step %d (%d steps, %d ships delayed)",
            self.model.current_step,
            ev.duration_steps,
            len(delayed_ships),
        )
        return rec

    def _apply_unexpected_arrival(self, ev: DisruptionEventConfig) -> dict[str, Any]:
        self.model._next_ship_idx += 1
        spec = make_unexpected_ship(
            ship_index=self.model._next_ship_idx,
            current_step=self.model.current_step,
            config=self.model.config,
            rng=self.model.rng,
            ship_class=ev.ship_class,
            moves=ev.moves,
            deadline_hours=ev.deadline_hours,
            announce_before_steps=ev.announce_before_steps,
        )
        self.model.ship_specs.append(spec)
        self.model.add_ship_agent(spec)
        rec = {
            "type": "unexpected_arrival",
            "target": spec.ship_id,
            "ship_class": spec.ship_class.value,
            "eta_step": spec.eta_step,
        }
        self.model.events_this_step.append(rec)
        logger.info("Disruption unexpected_arrival %s at step %d", spec.ship_id, self.model.current_step)
        return rec
