"""Tests for M3 – Cranes: no-passing rail rule, crane requests, handling, and departures."""

from __future__ import annotations

from portswarm.config import BerthConfig, CraneConfig, ScenarioConfig
from portswarm.model import PortModel
from portswarm.ontology.port_ontology import ShipClass, ShipSpec, ShipState


def test_cranes_never_cross_and_ship_finishes_on_zero_moves() -> None:
    cfg = ScenarioConfig(
        berths=[
            BerthConfig(id="berth-1", x=0, length_m=400.0, depth_m=18.0),
            BerthConfig(id="berth-2", x=1, length_m=400.0, depth_m=18.0),
        ],
        cranes=[
            CraneConfig(id="crane-01", position=0, moves_per_hour=30.0),
            CraneConfig(id="crane-02", position=2, moves_per_hour=30.0),
            CraneConfig(id="crane-03", position=4, moves_per_hour=30.0),
            CraneConfig(id="crane-04", position=6, moves_per_hour=30.0),
        ],
        rail_positions_per_berth=4,
    )
    ships = [
        ShipSpec(
            ship_id="ship-001",
            ship_class=ShipClass.MAINLINE,
            length_m=340.0,
            draft_m=15.0,
            moves=120,
            max_cranes=4,
            priority=2,
            eta_step=8,
            departure_deadline=100,
            announce_step=1,
        ),
        ShipSpec(
            ship_id="ship-002",
            ship_class=ShipClass.FEEDER,
            length_m=180.0,
            draft_m=10.0,
            moves=80,
            max_cranes=2,
            priority=1,
            eta_step=40,
            departure_deadline=140,
            announce_step=25,
        ),
    ]
    model = PortModel(config=cfg, strategy="mas", seed=21, ships_override=ships, enable_cranes=True)
    ordered_ids = ["crane-01", "crane-02", "crane-03", "crane-04"]

    for _ in range(100):
        model.step()
        positions = [model.crane_agents[cid].position for cid in ordered_ids]
        assert positions == sorted(positions)
        assert len(set(positions)) == len(positions), f"Crane collision detected: {positions}"

    s1 = model.ship_agents["ship-001"]
    s2 = model.ship_agents["ship-002"]
    assert s1.state == ShipState.DEPARTED
    assert s1.moves_left == 0
    assert s2.state == ShipState.DEPARTED
    assert s2.moves_left == 0
    # Cranes were released back to idle after departures
    assert all(c.assigned_ship is None for c in model.crane_agents.values())
    # Mainline ship with max_cranes=4 pulled at least one crane from neighbouring berth
    assert model.crane_rebalance_count >= 1
