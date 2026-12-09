"""Tests for M6 – Visual server: snapshot schema, replays, narrator, FastAPI & WebSocket."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from portswarm.config import ScenarioConfig
from portswarm.model import PortModel
from portswarm.server.api import app
from portswarm.server.narrator import Narrator
from portswarm.server.replay import load_replay, record_replay
from portswarm.server.snapshot import StepSnapshot, build_snapshot


def test_snapshot_schema_and_replay_reproducibility(tmp_path: Path) -> None:
    cfg = ScenarioConfig(name="test_m6", duration_steps=40, seed=42)
    path1 = record_replay(cfg, strategy="mas", seed=42, steps=40, runs_dir=tmp_path)
    assert path1.exists()

    rep1 = load_replay(path1.stem, runs_dir=tmp_path)
    assert rep1 is not None
    assert len(rep1["snapshots"]) == 40
    # Validate every snapshot against Pydantic StepSnapshot
    for snap in rep1["snapshots"]:
        validated = StepSnapshot.model_validate(snap)
        assert validated.strategy == "mas"

    # Second run reproduces identical snapshots
    m2 = PortModel(config=cfg, strategy="mas", seed=42)
    narr = Narrator()
    for idx in range(40):
        m2.step()
        s2 = build_snapshot(m2, narrator=narr).model_dump(by_alias=True)
        assert s2 == rep1["snapshots"][idx]


def test_narrator_recognises_core_episodes() -> None:
    narr = Narrator()
    caps = narr.process_step(
        step=10,
        messages=[
            {"channel": "blackboard", "performative": "claim", "sender": "truck-01", "receiver": "crane-01"}
        ],
        events=[{"type": "crane_failure", "target": "crane-03"}],
        decisions=[
            {"agent": "ship-001", "type": "constraint_relaxation", "options": [], "chosen": "relax_round_1", "reason": "tight"},
            {"agent": "ship-002", "type": "berth_choice", "options": [{}], "chosen": "berth-1", "reason": "best"},
            {"agent": "port-authority", "type": "agent_suspension", "options": [], "chosen": "berth-2", "reason": "timeout"},
        ],
        swap_events=[{"ship_a": "ship-001", "ship_b": "ship-003", "berth_id": "berth-1"}],
        rebalance_events=[{"crane_id": "crane-04", "berth_id": "berth-2", "ship_id": "ship-004"}],
        weather_storm=False,
        road_congestion=0.9,
    )
    concepts = {c.concept for c in caps}
    assert "self_organisation" in concepts
    assert "emergent_behaviour" in concepts
    assert "constraint_relaxation" in concepts
    assert "contract_net" in concepts
    assert "coordination_monitoring" in concepts
    assert "blackboard_communication" in concepts
    assert "more_agents_not_better" in concepts


def test_fastapi_endpoints_and_websocket() -> None:
    client = TestClient(app)
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    r_scen = client.get("/api/scenarios")
    assert r_scen.status_code == 200
    assert any(s["name"] == "e1_normal" for s in r_scen.json())

    with client.websocket_connect("/ws/live") as ws:
        init_msg = ws.receive_json()
        assert init_msg["type"] == "snapshot"
        assert init_msg["data"]["step"] == 0

        ws.send_json({"cmd": "step"})
        step_msg = ws.receive_json()
        assert step_msg["type"] == "snapshot"
        assert step_msg["data"]["step"] == 1

        ws.send_json({"cmd": "inspect", "agent_id": "berth-1"})
        insp = ws.receive_json()
        assert insp["type"] == "agent_detail"
        assert insp["data"]["id"] == "berth-1"
