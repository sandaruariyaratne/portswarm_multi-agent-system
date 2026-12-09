"""Pydantic configuration models and YAML loader for PortSwarm scenarios."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field


class BerthConfig(BaseModel):
    """Configuration for a single quay berth."""

    id: str
    x: int = Field(ge=0)
    length_m: float = Field(gt=0, default=350.0)
    depth_m: float = Field(gt=0, default=16.0)


class CraneConfig(BaseModel):
    """Configuration for a single quay crane on the shared rail."""

    id: str
    position: int = Field(ge=0)
    moves_per_hour: float = Field(gt=0, default=28.0)


class ShipClassConfig(BaseModel):
    """Distribution parameters for a vessel class."""

    length_range: tuple[float, float]
    draft_range: tuple[float, float]
    moves_range: tuple[int, int]
    max_cranes: int = Field(ge=1)
    priority: int = Field(ge=1)
    allowed_stay_hours: float = Field(gt=0)


class UtilityWeightsConfig(BaseModel):
    """Weights for the Ship agent's local proposal utility function."""

    w1_wait: float = 1.0
    w2_late: float = 3.0
    w3_cranes: float = 2.0
    # Best fit: per 100 m of unused berth length, so small ships leave big berths free
    w4_fit: float = 3.0


class DisruptionEventConfig(BaseModel):
    """Scheduled disruption event in a scenario YAML."""

    type: Literal["unexpected_arrival", "crane_failure", "storm"]
    step: int = Field(ge=0)
    # crane_failure
    crane_id: str | None = None
    repair_steps: int = Field(default=36, ge=1)
    # storm
    duration_steps: int = Field(default=72, ge=1)
    wind_kmh: float = Field(default=80.0, ge=0.0)
    eta_delay_steps: int = Field(default=72, ge=0)
    # unexpected_arrival
    ship_class: Literal["mainline", "feeder"] = "mainline"
    moves: int | None = None
    deadline_hours: float | None = None
    announce_before_steps: int = Field(default=6, ge=1)


class TruckConfig(BaseModel):
    """Phase 2 truck, blackboard, yard, and congestion configuration."""

    enabled: bool = False
    count: int = Field(default=15, ge=0)
    free_flow_minutes: float = Field(default=4.0, gt=0)
    road_capacity: float = Field(default=20.0, gt=0)
    alpha: float = Field(default=0.8, ge=0)
    beta: float = Field(default=2.0, gt=0)
    stale_after_steps: int = Field(default=6, ge=1)
    # Jobs a crane may have posted that no truck has loaded yet. A crane hands a
    # container to a truck and carries on; it does not wait for yard delivery.
    max_open_jobs_per_crane: int = Field(default=2, ge=1)
    yard_blocks: int = Field(default=6, ge=1)
    yard_block_capacity: int = Field(default=5000, ge=1)
    truck_events: list[dict[str, Any]] = Field(default_factory=list)


class StoryChapterConfig(BaseModel):
    """Chapter metadata for guided StoryMode replays."""

    id: str
    title: str
    concept: str
    start_step: int = Field(ge=0)
    end_step: int = Field(ge=0)
    focus_agents: list[str] = Field(default_factory=list)
    explanation: str
    action: Literal["play", "comparison"] = "play"


def _default_berths() -> list[BerthConfig]:
    return [
        BerthConfig(id="berth-1", x=0, length_m=400.0, depth_m=18.0),
        BerthConfig(id="berth-2", x=1, length_m=380.0, depth_m=17.0),
        BerthConfig(id="berth-3", x=2, length_m=360.0, depth_m=16.5),
        BerthConfig(id="berth-4", x=3, length_m=340.0, depth_m=15.5),
        BerthConfig(id="berth-5", x=4, length_m=320.0, depth_m=15.0),
        BerthConfig(id="berth-6", x=5, length_m=300.0, depth_m=14.0),
    ]


def _default_cranes() -> list[CraneConfig]:
    # 16 quay cranes spread along the 24 rail positions (2-3 per berth at the start)
    return [
        CraneConfig(id=f"crane-{i + 1:02d}", position=(i * 3) // 2, moves_per_hour=28.0)
        for i in range(16)
    ]


class ScenarioConfig(BaseModel):
    """Complete scenario configuration for PortModel."""

    name: str = "e1_normal"
    description: str = ""
    seed: int = 42
    step_minutes: int = Field(default=5, ge=1)
    duration_steps: int = Field(default=2016, ge=1)  # 7 days at 5 min/step
    announce_horizon_hours: float = Field(default=6.0, gt=0)
    cfp_reply_window_steps: int = Field(default=2, ge=1)
    max_relaxation_rounds: int = Field(default=3, ge=1)
    storm_wind_threshold_kmh: float = Field(default=65.0, ge=0)
    base_wind_kmh: float = Field(default=15.0, ge=0)
    monitor_timeout_limit: int = Field(default=3, ge=1)
    arrival_rate_per_hour: float = Field(default=0.34, gt=0)
    mainline_share: float = Field(default=0.35, ge=0.0, le=1.0)
    rail_positions_per_berth: int = Field(default=4, ge=1)
    swap_enabled: bool = True
    # Re-negotiation: an idle berth announces itself, and ships holding a much
    # later slot elsewhere may run a fresh Contract-Net round to move earlier.
    rebid_enabled: bool = True
    berth_idle_announce_steps: int = Field(default=3, ge=1)
    rebid_min_gain_steps: int = Field(default=6, ge=1)
    rebid_cooldown_steps: int = Field(default=6, ge=1)
    # Rolling window (hours) for the recovery_steps metric.
    recovery_window_hours: float = Field(default=24.0, gt=0)

    mainline: ShipClassConfig = Field(
        default_factory=lambda: ShipClassConfig(
            length_range=(300.0, 390.0),
            draft_range=(14.0, 16.0),
            moves_range=(1500, 3600),
            max_cranes=4,
            priority=2,
            allowed_stay_hours=36.0,
        )
    )
    feeder: ShipClassConfig = Field(
        default_factory=lambda: ShipClassConfig(
            length_range=(150.0, 200.0),
            draft_range=(9.0, 12.0),
            moves_range=(300, 800),
            max_cranes=2,
            priority=1,
            allowed_stay_hours=18.0,
        )
    )
    utility_weights: UtilityWeightsConfig = Field(default_factory=UtilityWeightsConfig)
    berths: list[BerthConfig] = Field(default_factory=_default_berths)
    cranes: list[CraneConfig] = Field(default_factory=_default_cranes)
    trucks: TruckConfig = Field(default_factory=TruckConfig)
    events: list[DisruptionEventConfig] = Field(default_factory=list)
    story_chapters: list[StoryChapterConfig] = Field(default_factory=list)

    @property
    def steps_per_hour(self) -> float:
        return 60.0 / float(self.step_minutes)

    def hours_to_steps(self, hours: float) -> int:
        return max(1, int(round(hours * self.steps_per_hour)))

    def minutes_to_steps(self, minutes: float) -> int:
        return max(1, int(round(minutes / float(self.step_minutes))))


def load_config(path: str | Path) -> ScenarioConfig:
    """Load and validate a ScenarioConfig from a YAML file."""
    with Path(path).open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    return ScenarioConfig.model_validate(raw)
