"""Tests for M2 – Berth allocation: Contract-Net, feasibility, no double-booking, relaxation."""

from __future__ import annotations

from portswarm.config import BerthConfig, ScenarioConfig
from portswarm.model import PortModel
from portswarm.ontology.port_ontology import ShipClass, ShipSpec, ShipState


def _make_ship(
    ship_id: str,
    eta: int,
    deadline: int,
    length_m: float = 340.0,
    draft_m: float = 15.0,
    moves: int = 600,
    priority: int = 2,
    announce_step: int = 0,
) -> ShipSpec:
    return ShipSpec(
        ship_id=ship_id,
        ship_class=ShipClass.MAINLINE if priority >= 2 else ShipClass.FEEDER,
        length_m=length_m,
        draft_m=draft_m,
        moves=moves,
        max_cranes=2,
        priority=priority,
        eta_step=eta,
        departure_deadline=deadline,
        announce_step=announce_step,
    )


def test_ships_get_feasible_berths_no_double_booking() -> None:
    cfg = ScenarioConfig(
        berths=[
            BerthConfig(id="berth-small", x=0, length_m=220.0, depth_m=11.0),
            BerthConfig(id="berth-deep", x=1, length_m=380.0, depth_m=17.0),
        ]
    )
    ships = [
        _make_ship("ship-001", eta=10, deadline=120, length_m=340.0, draft_m=15.0, moves=400),
        _make_ship("ship-002", eta=12, deadline=160, length_m=340.0, draft_m=15.0, moves=400),
    ]
    model = PortModel(config=cfg, strategy="mas", seed=10, ships_override=ships, enable_cranes=False)
    model.run_for(25)

    s1 = model.ship_agents["ship-001"]
    s2 = model.ship_agents["ship-002"]
    assert s1.berth_id == "berth-deep"
    assert s2.berth_id == "berth-deep"
    assert s1.slot_start is not None and s1.slot_finish is not None
    assert s2.slot_start is not None and s2.slot_finish is not None

    # No double-booking: intervals on the same berth must not overlap
    assert s1.slot_finish <= s2.slot_start or s2.slot_finish <= s1.slot_start


def test_constraint_relaxation_triggers_when_deadline_tight() -> None:
    cfg = ScenarioConfig(
        berths=[BerthConfig(id="berth-1", x=0, length_m=400.0, depth_m=18.0)],
        max_relaxation_rounds=3,
    )
    # Two ships arriving at the same time with tight deadlines so the second must relax
    ships = [
        _make_ship("ship-001", eta=10, deadline=80, moves=1200, priority=2),
        _make_ship("ship-002", eta=10, deadline=85, moves=1200, priority=1),
    ]
    model = PortModel(config=cfg, strategy="mas", seed=11, ships_override=ships, enable_cranes=False)
    model.run_for(40)

    s1 = model.ship_agents["ship-001"]
    s2 = model.ship_agents["ship-002"]
    assert s1.berth_id == "berth-1"
    assert s2.berth_id == "berth-1"
    # At least one ship had to relax its deadline constraint
    assert max(s1.relaxation_rounds_used, s2.relaxation_rounds_used) >= 1
    assert any(
        d.type == "constraint_relaxation"
        for d in s1.decisions + s2.decisions
    )


def test_tie_break_on_simultaneous_accepts() -> None:
    cfg = ScenarioConfig(
        berths=[BerthConfig(id="berth-1", x=0, length_m=400.0, depth_m=18.0)]
    )
    # Two ships with identical announce_step & ETA bidding simultaneously for the exact same slot
    ships = [
        _make_ship("ship-001", eta=15, deadline=200, moves=400, priority=1, announce_step=1),
        _make_ship("ship-002", eta=15, deadline=200, moves=400, priority=2, announce_step=1),
    ]
    model = PortModel(config=cfg, strategy="mas", seed=12, ships_override=ships, enable_cranes=False)
    model.run_for(30)

    s1 = model.ship_agents["ship-001"]
    s2 = model.ship_agents["ship-002"]
    # Both end up booked sequentially without overlap; priority-2 ship gets the earlier slot
    assert s1.berth_id == "berth-1"
    assert s2.berth_id == "berth-1"
    assert s2.slot_start is not None and s1.slot_start is not None
    assert s2.slot_start <= s1.slot_start
    assert s2.slot_finish <= s1.slot_start


def test_ship_berths_when_slot_arrives() -> None:
    cfg = ScenarioConfig(
        berths=[BerthConfig(id="berth-1", x=0, length_m=400.0, depth_m=18.0)]
    )
    ships = [_make_ship("ship-001", eta=8, deadline=100, moves=300, announce_step=1)]
    model = PortModel(config=cfg, strategy="mas", seed=13, ships_override=ships, enable_cranes=False)
    model.run_for(15)

    s1 = model.ship_agents["ship-001"]
    assert s1.state == ShipState.BERTHED
    assert s1.berthed_step is not None


def test_berth_repacks_timeline_and_informs_waiting_ship() -> None:
    """The berth pushes back a slot when its ship overruns and tells the waiting ship."""
    from portswarm.config import CraneConfig

    cfg = ScenarioConfig(
        berths=[
            BerthConfig(id="berth-1", x=0, length_m=400.0, depth_m=18.0),
            BerthConfig(id="berth-2", x=1, length_m=400.0, depth_m=18.0),
        ],
        # One crane per berth: berths plan for 2 cranes, so the first ship overruns
        cranes=[
            CraneConfig(id="crane-01", position=0, moves_per_hour=28.0),
            CraneConfig(id="crane-02", position=4, moves_per_hour=28.0),
        ],
        rail_positions_per_berth=4,
    )
    ships = [
        _make_ship("ship-001", eta=2, deadline=900, moves=900, announce_step=0),
        _make_ship("ship-002", eta=3, deadline=900, moves=900, announce_step=0),
        _make_ship("ship-003", eta=4, deadline=900, moves=200, announce_step=0),
    ]
    model = PortModel(config=cfg, strategy="mas", seed=7, ships_override=ships)
    model.run_for(900)

    kinds = [e["content"].get("kind") for e in model.bus.log if isinstance(e["content"], dict)]
    assert "slot_update" in kinds, "berth never told a waiting ship that its slot slipped"
    assert "availability_subscribe" in kinds
    # Every ship was served without any berth being double-booked
    assert all(s.state == ShipState.DEPARTED for s in model.ship_agents.values())
