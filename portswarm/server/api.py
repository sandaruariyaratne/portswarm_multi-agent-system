"""FastAPI server for PortSwarm: WebSocket live simulation, replays, and experiment results."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from portswarm.config import ScenarioConfig, load_config
from portswarm.metrics.analysis import compute_butterfly_effect, mann_whitney_test, mean_ci_95
from portswarm.model import PortModel
from portswarm.server.narrator import Narrator
from portswarm.server.replay import list_replays, load_replay
from portswarm.server.snapshot import build_agent_detail, build_snapshot

logger = logging.getLogger(__name__)

EXPERIMENTS_DIR = Path("portswarm/experiments")
RESULTS_DIR = Path("results")
RUNS_DIR = Path("runs")
FRONTEND_DIST = Path("frontend/dist")

app = FastAPI(title="PortSwarm Visual Server", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_scenario(name: str) -> ScenarioConfig:
    candidate = EXPERIMENTS_DIR / f"{name}.yaml"
    if candidate.exists():
        return load_config(candidate)
    return ScenarioConfig(name=name)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/scenarios")
def get_scenarios() -> list[dict[str, str]]:
    if not EXPERIMENTS_DIR.exists():
        return []
    out: list[dict[str, str]] = []
    for p in sorted(EXPERIMENTS_DIR.glob("*.yaml")):
        cfg = load_config(p)
        out.append({"name": p.stem, "description": cfg.description})
    return out


@app.get("/api/replays")
def get_replays() -> list[dict[str, Any]]:
    return list_replays(RUNS_DIR)


@app.get("/api/replays/{name}")
def get_replay(name: str) -> dict[str, Any]:
    data = load_replay(name, RUNS_DIR)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Replay '{name}' not found")
    return data


@app.get("/api/results")
def get_results() -> dict[str, Any]:
    """Serve experiment CSV summaries, CIs, Mann-Whitney tests, butterfly curve, and E5 scaling."""
    if not RESULTS_DIR.exists():
        return {"experiments": {}}

    experiments: dict[str, Any] = {}
    for csv_path in sorted(RESULTS_DIR.glob("e*.csv")):
        if csv_path.stem.endswith("_summary"):
            continue
        df = pd.read_csv(csv_path)
        exp_name = csv_path.stem
        if "fleet_size" in df.columns:
            scaling = []
            for fleet, grp in df.groupby("fleet_size"):
                tp_m, tp_lo, tp_hi = mean_ci_95(grp["throughput_moves_per_hour"].tolist())
                tt_m, _, _ = mean_ci_95(grp["truck_turnaround_minutes"].tolist())
                emp_m, _, _ = mean_ci_95(grp["truck_empty_trip_ratio"].tolist())
                cw_m, _, _ = mean_ci_95(grp["crane_wait_for_truck_ratio"].tolist())
                rc_m, _, _ = mean_ci_95(grp["road_congestion"].tolist())
                scaling.append(
                    {
                        "fleet_size": int(fleet),
                        "throughput_mean": round(tp_m, 2),
                        "throughput_ci_low": round(tp_lo, 2),
                        "throughput_ci_high": round(tp_hi, 2),
                        "turnaround_mean": round(tt_m, 2),
                        "empty_trip_ratio_mean": round(emp_m, 4),
                        "crane_wait_ratio_mean": round(cw_m, 4),
                        "road_congestion_mean": round(rc_m, 4),
                    }
                )
            experiments[exp_name] = {"type": "scaling", "rows": scaling}
            continue

        metrics_to_report = [
            "avg_wait_hours",
            "berth_utilisation",
            "throughput_moves_per_hour",
            "deadline_miss_rate",
            "recovery_steps",
            "swap_count",
            "crane_rebalance_count",
            "berth_switch_count",
        ]
        summary: dict[str, Any] = {}
        for metric in metrics_to_report:
            if metric not in df.columns:
                continue
            mas_vals = df[df["strategy"] == "mas"][metric].tolist()
            fcfs_vals = df[df["strategy"] == "fcfs"][metric].tolist()
            m_mean, m_lo, m_hi = mean_ci_95(mas_vals)
            entry: dict[str, Any] = {
                "mas": {"mean": round(m_mean, 4), "ci_low": round(m_lo, 4), "ci_high": round(m_hi, 4)}
            }
            if fcfs_vals:
                f_mean, f_lo, f_hi = mean_ci_95(fcfs_vals)
                u_stat, p_val = mann_whitney_test(mas_vals, fcfs_vals)
                entry["fcfs"] = {
                    "mean": round(f_mean, 4),
                    "ci_low": round(f_lo, 4),
                    "ci_high": round(f_hi, 4),
                }
                entry["mann_whitney_u"] = round(u_stat, 2)
                entry["p_value"] = round(p_val, 6)
            summary[metric] = entry

        experiments[exp_name] = {"type": "comparison", "metrics": summary}

    butterfly_path = RESULTS_DIR / "e3_butterfly_curve.json"
    if butterfly_path.exists():
        import json

        experiments["e3_butterfly"] = json.loads(butterfly_path.read_text(encoding="utf-8"))

    return {"experiments": experiments}


class _LiveSession:
    def __init__(self) -> None:
        self.scenario_name = "e1_normal"
        self.strategy = "mas"
        self.seed = 42
        self.speed_sps = 4.0
        self.running = False
        self.model = self._build_model()
        self.narrator = Narrator()

    def _build_model(self) -> PortModel:
        cfg = _load_scenario(self.scenario_name)
        return PortModel(config=cfg, strategy=self.strategy, seed=self.seed)  # type: ignore[arg-type]

    def reset(self) -> None:
        self.model = self._build_model()
        self.narrator = Narrator()

    def step_payload(self) -> dict[str, Any]:
        self.model.step()
        snap = build_snapshot(self.model, narrator=self.narrator)
        return {"type": "snapshot", "data": snap.model_dump(by_alias=True)}

    def current_payload(self) -> dict[str, Any]:
        snap = build_snapshot(self.model, narrator=None)
        return {"type": "snapshot", "data": snap.model_dump(by_alias=True)}


@app.websocket("/ws/live")
async def ws_live(websocket: WebSocket) -> None:
    await websocket.accept()
    session = _LiveSession()
    await websocket.send_json(session.current_payload())

    async def runner() -> None:
        last_step_at = 0.0
        while True:
            if session.running and session.model.current_step < session.model.config.duration_steps:
                interval = 1.0 / max(0.05, session.speed_sps)
                now = time.monotonic()
                if now - last_step_at >= interval:
                    last_step_at = now
                    payload = session.step_payload()
                    await websocket.send_json(payload)
                await asyncio.sleep(0.05)
            else:
                if session.model.current_step >= session.model.config.duration_steps:
                    session.running = False
                last_step_at = 0.0
                await asyncio.sleep(0.05)

    loop_task = asyncio.create_task(runner())
    try:
        while True:
            msg = await websocket.receive_json()
            cmd = msg.get("cmd") or msg.get("type")
            if cmd == "play":
                session.running = True
            elif cmd == "pause":
                session.running = False
            elif cmd == "step":
                session.running = False
                await websocket.send_json(session.step_payload())
            elif cmd == "reset":
                session.running = False
                if "seed" in msg:
                    session.seed = int(msg["seed"])
                session.reset()
                await websocket.send_json(session.current_payload())
            elif cmd == "set_speed":
                session.speed_sps = max(0.05, float(msg.get("steps_per_second", 4.0)))
            elif cmd == "set_strategy":
                session.running = False
                session.strategy = str(msg.get("strategy", "mas"))
                session.reset()
                await websocket.send_json(session.current_payload())
            elif cmd == "set_scenario":
                session.running = False
                session.scenario_name = str(msg.get("name", "e1_normal"))
                session.reset()
                await websocket.send_json(session.current_payload())
            elif cmd == "inject":
                ev_type = str(msg.get("event", "crane_failure"))
                target = msg.get("target")
                session.model.inject_event(ev_type, target=target)
                await websocket.send_json(session.current_payload())
            elif cmd == "set_trucks":
                count = int(msg.get("count", 15))
                if hasattr(session.model, "set_truck_count"):
                    session.model.set_truck_count(count)
                    await websocket.send_json(session.current_payload())
            elif cmd == "inspect":
                agent_id = str(msg.get("agent_id", ""))
                detail = build_agent_detail(session.model, agent_id)
                await websocket.send_json({"type": "agent_detail", "data": detail})
    except WebSocketDisconnect:
        pass
    finally:
        loop_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await loop_task


# Single-service deployment (e.g. Hugging Face Spaces): serve the built React app
# from the same origin as the API. Mounted last so /api and /ws routes take priority.
# In local development the Vite dev server serves the frontend instead.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
