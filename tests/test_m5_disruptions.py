"""Tests for M5 – Disruptions: crane failure self-organisation, storm, Port Authority monitoring, E2 & E3."""

from __future__ import annotations

from portswarm.config import BerthConfig, CraneConfig, DisruptionEventConfig, ScenarioConfig, load_config
from portswarm.metrics.analysis import compute_butterfly_effect, mann_whitney_test, mean_ci_95
from portswarm.model import PortModel
from portswarm.ontology.port_ontology import CraneStatus, ShipClass, ShipSpec


def test_crane_failure_triggers_rebalance_and_recovery() -> None:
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
        events=[DisruptionEventConfig(type="crane_failure", step=12, crane_id="crane-01", repair_steps=20)],
    )
    ships = [
        ShipSpec(
            ship_id="ship-001",
            ship_class=ShipClass.MAINLINE,
            length_m=340.0,
            draft_m=15.0,
            moves=200,
            max_cranes=3,
            priority=2,
            eta_step=8,
            departure_deadline=120,
            announce_step=1,
        )
    ]
    model = PortModel(config=cfg, strategy="mas", seed=31, ships_override=ships)
    model.run_for(15)
    assert model.crane_agents["crane-01"].status == CraneStatus.FAILED

    model.run_for(30)
    # Crane-01 repaired and neighbouring cranes rebalanced to help berth-1
    assert model.crane_agents["crane-01"].status != CraneStatus.FAILED
    assert model.crane_rebalance_count >= 1


def test_storm_stops_cranes_and_butterfly_effect_detected() -> None:
    base_cfg = load_config("portswarm/experiments/e3_storm_butterfly.yaml")
    no_storm_cfg = base_cfg.model_copy(update={"events": [], "duration_steps": 900})
    storm_cfg = base_cfg.model_copy(update={"duration_steps": 900})

    m_base = PortModel(config=no_storm_cfg, strategy="mas", seed=42)
    m_storm = PortModel(config=storm_cfg, strategy="mas", seed=42)

    m_base.run_for(900)
    m_storm.run_for(900)

    bf = compute_butterfly_effect(m_base, m_storm, storm_start=500, storm_end=572)
    assert bf["total_affected_count"] > 0
    assert bf["max_cumulative_divergence"] > 0.0
    assert len(bf["divergence_curve"]) == 900


def test_port_authority_suspends_unresponsive_agent() -> None:
    cfg = ScenarioConfig(
        berths=[BerthConfig(id="berth-1", x=0, length_m=400.0, depth_m=18.0)],
        monitor_timeout_limit=2,
    )
    model = PortModel(config=cfg, strategy="mas", seed=33, ships_override=[], enable_cranes=False)
    pa = model.port_authority
    pa.watch_deadline("conv-test-1", "berth-1", reply_by=2)
    pa.watch_deadline("conv-test-2", "berth-1", reply_by=3)
    model.run_for(6)
    assert model.berth_agents["berth-1"].suspended is True
    assert "berth-1" in pa.beliefs["suspended_agents"]


def test_stats_helpers() -> None:
    m, lo, hi = mean_ci_95([1.0, 2.0, 3.0, 4.0, 5.0])
    assert abs(m - 3.0) < 1e-6
    assert lo < m < hi
    u, p = mann_whitney_test([1.0, 2.0, 3.0], [10.0, 11.0, 12.0])
    assert u == 0.0
    assert p <= 0.1
