"""Deterministic synthetic ship arrival generator (Poisson process)."""

from __future__ import annotations

import numpy as np

from portswarm.config import ScenarioConfig
from portswarm.ontology.port_ontology import ShipClass, ShipSpec


def generate_ships(
    config: ScenarioConfig,
    rng: np.random.Generator,
) -> list[ShipSpec]:
    """Generate a reproducible sequence of arriving ships for the full scenario."""
    ships: list[ShipSpec] = []
    rate_per_step = config.arrival_rate_per_hour / config.steps_per_hour
    announce_steps = config.hours_to_steps(config.announce_horizon_hours)

    t_float = 0.0
    idx = 0
    # Leave a small buffer at the end so ships arriving near the end still fit within horizon
    max_arrival_step = max(1, config.duration_steps - config.hours_to_steps(6.0))

    while True:
        inter_arrival = float(rng.exponential(1.0 / rate_per_step))
        t_float += inter_arrival
        eta_step = int(round(t_float))
        if eta_step >= max_arrival_step:
            break

        idx += 1
        is_mainline = float(rng.random()) < config.mainline_share
        ship_class = ShipClass.MAINLINE if is_mainline else ShipClass.FEEDER
        cls_cfg = config.mainline if is_mainline else config.feeder

        length_m = float(round(rng.uniform(*cls_cfg.length_range), 1))
        draft_m = float(round(rng.uniform(*cls_cfg.draft_range), 1))
        moves = int(rng.integers(cls_cfg.moves_range[0], cls_cfg.moves_range[1] + 1))
        stay_steps = config.hours_to_steps(cls_cfg.allowed_stay_hours)

        ships.append(
            ShipSpec(
                ship_id=f"ship-{idx:03d}",
                ship_class=ship_class,
                length_m=length_m,
                draft_m=draft_m,
                moves=moves,
                max_cranes=cls_cfg.max_cranes,
                priority=cls_cfg.priority,
                eta_step=eta_step,
                departure_deadline=eta_step + stay_steps,
                announce_step=max(0, eta_step - announce_steps),
            )
        )

    return ships


def make_unexpected_ship(
    ship_index: int,
    current_step: int,
    config: ScenarioConfig,
    rng: np.random.Generator,
    ship_class: str = "mainline",
    moves: int | None = None,
    deadline_hours: float | None = None,
    announce_before_steps: int = 6,
) -> ShipSpec:
    """Create an unexpected extra ship arriving soon after `current_step`."""
    cls_enum = ShipClass(ship_class)
    cls_cfg = config.mainline if cls_enum == ShipClass.MAINLINE else config.feeder
    eta_step = current_step + announce_before_steps
    stay_hours = deadline_hours if deadline_hours is not None else cls_cfg.allowed_stay_hours
    actual_moves = (
        moves
        if moves is not None
        else int(rng.integers(cls_cfg.moves_range[0], cls_cfg.moves_range[1] + 1))
    )
    return ShipSpec(
        ship_id=f"ship-{ship_index:03d}",
        ship_class=cls_enum,
        length_m=float(round(rng.uniform(*cls_cfg.length_range), 1)),
        draft_m=float(round(rng.uniform(*cls_cfg.draft_range), 1)),
        moves=actual_moves,
        max_cranes=cls_cfg.max_cranes,
        priority=cls_cfg.priority,
        eta_step=eta_step,
        departure_deadline=eta_step + config.hours_to_steps(stay_hours),
        announce_step=current_step,
    )
