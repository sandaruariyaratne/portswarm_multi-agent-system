"""Replay recorder and loader for deterministic playback in the frontend."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from portswarm.config import ScenarioConfig, load_config
from portswarm.model import PortModel
from portswarm.server.narrator import Narrator
from portswarm.server.snapshot import build_agent_detail, build_snapshot

DEFAULT_RUNS_DIR = Path("runs")


def record_replay(
    config: ScenarioConfig | str | Path,
    strategy: Literal["mas", "fcfs"] = "mas",
    seed: int | None = None,
    steps: int | None = None,
    runs_dir: Path | str = DEFAULT_RUNS_DIR,
) -> Path:
    """Run a simulation, record per-step snapshots, and save to `runs/<scenario>_<strategy>_<seed>.json`."""
    cfg = load_config(config) if isinstance(config, (str, Path)) else config.model_copy(deep=True)
    actual_seed = seed if seed is not None else cfg.seed
    total_steps = steps if steps is not None else cfg.duration_steps

    model = PortModel(config=cfg, strategy=strategy, seed=actual_seed)
    narrator = Narrator()
    snapshots: list[dict] = []

    for _ in range(total_steps):
        model.step()
        snap = build_snapshot(model, narrator=narrator)
        snapshots.append(snap.model_dump(by_alias=True))

    agent_details = {
        name: build_agent_detail(model, name)
        for name in list(model.ship_agents) + list(model.berth_agents) + list(model.crane_agents) + list(model.truck_agents) + ["port-authority"]
        if build_agent_detail(model, name) is not None
    }

    out_dir = Path(runs_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{cfg.name}_{strategy}_{actual_seed}.json"
    out_file = out_dir / filename
    payload = {
        "name": filename[:-5],
        "scenario": cfg.name,
        "strategy": strategy,
        "seed": actual_seed,
        "steps": total_steps,
        "story_chapters": [ch.model_dump() for ch in cfg.story_chapters],
        "snapshots": snapshots,
        "agent_details": agent_details,
    }
    out_file.write_text(json.dumps(payload), encoding="utf-8")
    return out_file


def list_replays(runs_dir: Path | str = DEFAULT_RUNS_DIR) -> list[dict]:
    """List available replay JSON metadata in `runs/`."""
    path = Path(runs_dir)
    if not path.exists():
        return []
    items: list[dict] = []
    for f in sorted(path.glob("*.json")):
        parts = f.stem.rsplit("_", 2)
        items.append(
            {
                "name": f.stem,
                "scenario": parts[0] if len(parts) == 3 else f.stem,
                "strategy": parts[1] if len(parts) == 3 else "mas",
                "seed": int(parts[2]) if len(parts) == 3 and parts[2].isdigit() else 42,
                "size_kb": round(f.stat().st_size / 1024, 1),
            }
        )
    return items


def load_replay(name: str, runs_dir: Path | str = DEFAULT_RUNS_DIR) -> dict | None:
    """Load a recorded replay JSON by stem name."""
    safe_name = Path(name).name
    if safe_name.endswith(".json"):
        safe_name = safe_name[:-5]
    file_path = Path(runs_dir) / f"{safe_name}.json"
    if not file_path.exists():
        return None
    return json.loads(file_path.read_text(encoding="utf-8"))
