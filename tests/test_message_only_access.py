"""Agents learn about each other only through messages or the environment (CLAUDE.md rule 1)."""

from __future__ import annotations

import ast
from pathlib import Path

from portswarm.config import BerthConfig, ScenarioConfig
from portswarm.model import PortModel
from portswarm.ontology.port_ontology import ShipClass, ShipSpec

AGENT_DIR = Path(__file__).resolve().parents[1] / "portswarm" / "agents"


def _ship(ship_id: str, eta: int) -> ShipSpec:
    return ShipSpec(
        ship_id=ship_id,
        ship_class=ShipClass.MAINLINE,
        length_m=340.0,
        draft_m=15.0,
        moves=400,
        max_cranes=2,
        priority=2,
        eta_step=eta,
        departure_deadline=eta + 200,
        announce_step=0,
    )


def test_agent_code_never_touches_other_agents_directly() -> None:
    """No agent module reaches into the model's agent registries or another agent's beliefs."""
    forbidden_attrs = {"ship_agents", "berth_agents", "crane_agents", "truck_agents", "port_authority"}
    offenders: list[str] = []
    for path in AGENT_DIR.glob("*.py"):
        if path.name == "port_authority.py":
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Attribute) and node.attr in forbidden_attrs:
                offenders.append(f"{path.name}:{node.lineno} .{node.attr}")
            if isinstance(node, ast.Attribute) and node.attr == "beliefs":
                owner = node.value
                if not (isinstance(owner, ast.Name) and owner.id == "self"):
                    offenders.append(f"{path.name}:{node.lineno} foreign .beliefs")
    assert offenders == []


def test_ship_learns_berths_from_port_authority_by_message() -> None:
    cfg = ScenarioConfig(
        berths=[
            BerthConfig(id="berth-1", x=0, length_m=380.0, depth_m=17.0),
            BerthConfig(id="berth-2", x=1, length_m=380.0, depth_m=17.0),
        ]
    )
    model = PortModel(config=cfg, strategy="mas", seed=5, ships_override=[_ship("ship-001", 30)], enable_cranes=False)
    model.run_for(5)
    log = model.bus.log
    assert any(e["content"].get("kind") == "directory_lookup" and e["receiver"] == "port-authority" for e in log)
    assert any(e["content"].get("kind") == "directory" and e["receiver"] == "ship-001" for e in log)
    assert sorted(model.ship_agents["ship-001"].beliefs["berth_directory"]) == ["berth-1", "berth-2"]


def test_port_authority_watches_cfp_deadlines_from_message_space() -> None:
    cfg = ScenarioConfig(berths=[BerthConfig(id="berth-1", x=0, length_m=380.0, depth_m=17.0)])
    model = PortModel(config=cfg, strategy="mas", seed=5, ships_override=[_ship("ship-001", 30)], enable_cranes=False)
    watched: set[str] = set()
    for _ in range(8):
        model.step()
        watched |= {agent for (_, agent) in model.port_authority._watched_deadlines}
        watched |= set(model.port_authority.beliefs["missed_deadlines"])
    cfps = [e for e in model.bus.log if e["performative"] == "cfp"]
    assert cfps, "ship should have sent a CFP"
    assert "berth-1" in watched
    assert model.port_authority.beliefs["missed_deadlines"] == {}  # berth replied in time


def test_road_sensor_counts_last_step_traffic() -> None:
    cfg = ScenarioConfig.model_validate({"trucks": {"enabled": True, "count": 6}})
    model = PortModel(config=cfg, strategy="mas", seed=3)
    for _ in range(60):
        driving_before = sum(1 for t in model.truck_agents.values() if t.is_driving)
        model.step()
        assert model.road.active_trucks == driving_before
