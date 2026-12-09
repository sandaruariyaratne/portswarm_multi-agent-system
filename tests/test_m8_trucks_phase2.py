"""Tests for M8 – Phase 2: Blackboard, Trucks, Congestion, Loose Coupling, Narrator, and E5."""

from __future__ import annotations

from portswarm.config import BerthConfig, CraneConfig, ScenarioConfig, TruckConfig, load_config
from portswarm.environment.yard import Yard
from portswarm.messaging.blackboard import Blackboard
from portswarm.messaging.bus import MessageBus
from portswarm.metrics.collectors import summarize_run
from portswarm.model import PortModel
from portswarm.ontology.port_ontology import CraneStatus, ShipClass, ShipSpec
from portswarm.server.narrator import Narrator
from portswarm.server.snapshot import build_snapshot


def test_blackboard_atomic_claim_never_double_claimed() -> None:
    bus = MessageBus()
    yard = Yard(num_blocks=4)
    bb = Blackboard(bus=bus, yard=yard)
    job = bb.post_job("crane-01", "berth-1", "ship-001", pickup_x=0.2, step=1)

    assert bb.claim_job(job.job_id, "truck-01", step=2) is True
    assert bb.claim_job(job.job_id, "truck-02", step=2) is False
    assert job.claimed_by == "truck-01"


def test_crane_cannot_finish_move_without_truck() -> None:
    cfg = ScenarioConfig(
        berths=[BerthConfig(id="berth-1", x=0, length_m=400.0, depth_m=18.0)],
        cranes=[CraneConfig(id="crane-01", position=0, moves_per_hour=30.0)],
        rail_positions_per_berth=4,
        trucks=TruckConfig(enabled=True, count=0),  # zero trucks!
    )
    ships = [
        ShipSpec(
            ship_id="ship-001",
            ship_class=ShipClass.FEEDER,
            length_m=180.0,
            draft_m=10.0,
            moves=100,
            max_cranes=1,
            priority=1,
            eta_step=8,
            departure_deadline=120,
            announce_step=1,
        )
    ]
    model = PortModel(config=cfg, strategy="mas", seed=51, ships_override=ships)
    model.run_for(30)

    ship = model.ship_agents["ship-001"]
    crane = model.crane_agents["crane-01"]
    assert ship.moves_left == 100
    assert crane.status == CraneStatus.WAITING_FOR_TRUCK


def test_trucks_join_and_leave_mid_run() -> None:
    cfg = ScenarioConfig(
        trucks=TruckConfig(enabled=True, count=4),
    )
    model = PortModel(config=cfg, strategy="mas", seed=52, ships_override=[])
    assert len(model.truck_agents) == 4
    assert len(model.port_authority.lookup("truck")) == 4

    model.set_truck_count(7)
    assert len(model.truck_agents) == 7
    assert len(model.port_authority.lookup("truck")) == 7

    model.set_truck_count(2)
    model.run_for(15)
    assert len(model.truck_agents) == 2
    assert len(model.port_authority.lookup("truck")) == 2


def test_narrator_recognises_phase2_episodes_in_demo_story() -> None:
    cfg = load_config("portswarm/experiments/demo_story.yaml")
    model = PortModel(config=cfg, strategy="mas", seed=cfg.seed)
    narrator = Narrator()

    concepts: set[str] = set()
    for _ in range(cfg.duration_steps):
        model.step()
        snap = build_snapshot(model, narrator=narrator)
        for cap in snap.captions:
            concepts.add(cap.concept)

    assert "blackboard_communication" in concepts
    assert "loosely_coupled_mas" in concepts


def test_e5_scaling_shows_congestion_and_diminishing_returns() -> None:
    cfg = load_config("portswarm/experiments/e5_truck_scaling.yaml")
    cfg.duration_steps = 400
    results = {}
    for count in (10, 20, 40):
        run_cfg = cfg.model_copy(deep=True)
        run_cfg.trucks.count = count
        m = PortModel(config=run_cfg, strategy="mas", seed=42)
        m.run_for(400)
        results[count] = summarize_run(m)

    assert results[40]["road_congestion"] > results[10]["road_congestion"]
    assert results[40]["truck_turnaround_minutes"] >= results[10]["truck_turnaround_minutes"]
    # More trucks help at first, but the last 20 trucks add less than the first 10 did
    gain_10_to_20 = results[20]["throughput_moves_per_hour"] - results[10]["throughput_moves_per_hour"]
    gain_20_to_40 = results[40]["throughput_moves_per_hour"] - results[20]["throughput_moves_per_hour"]
    assert gain_10_to_20 > 0
    assert gain_20_to_40 < gain_10_to_20


def test_crane_hands_container_to_truck_without_waiting_for_delivery() -> None:
    """A crane may post its next job once a truck has loaded the previous one."""
    from portswarm.messaging.blackboard import Blackboard, CraneJobQueue
    from portswarm.environment.yard import Yard
    from portswarm.messaging.bus import MessageBus

    bb = Blackboard(bus=MessageBus(), yard=Yard(num_blocks=2, capacity_per_block=100))
    q = CraneJobQueue()
    assert q.step(bb, "crane-01", "berth-1", "ship-001", 0.1, step=1, rate_per_step=2.5, max_open=1) == 0
    first = q.open_job_ids[0]
    # Limit reached: no second job until a truck loads the first
    q.step(bb, "crane-01", "berth-1", "ship-001", 0.1, step=2, rate_per_step=2.5, max_open=1)
    assert q.open_job_ids == [first]
    assert bb.claim_job(first, "truck-01", step=2)
    assert bb.try_load(first, step=3)
    # One spreader: the crane cannot load a second truck in the same step
    assert not bb.try_load(first, step=3)
    handed = q.step(bb, "crane-01", "berth-1", "ship-001", 0.1, step=3, rate_per_step=2.5, max_open=1)
    assert handed == bb.get_job(first).moves
    assert len(q.open_job_ids) == 1 and q.open_job_ids[0] != first
