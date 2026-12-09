"""Pydantic snapshot contract matching the React frontend TypeScript types."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

from portswarm.metrics.collectors import (
    compute_avg_wait_hours,
    compute_berth_utilisation,
    compute_deadline_misses,
    compute_road_congestion,
    compute_throughput_moves_per_hour,
)

if TYPE_CHECKING:
    from portswarm.model import PortModel
    from portswarm.server.narrator import Narrator


class WeatherSnapshot(BaseModel):
    wind_kmh: float
    storm: bool


class BerthSnapshot(BaseModel):
    id: str
    x: int
    length_m: float
    ship_id: str | None = None


class ShipSnapshot(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    ship_class: str = Field(alias="class")
    state: str
    berth_id: str | None = None
    moves_total: int
    moves_left: int
    eta_step: int
    deadline_step: int
    late: bool
    at_risk: bool = False
    priority: int = 1
    slot_start: int | None = None
    slot_finish: int | None = None


class CraneSnapshot(BaseModel):
    id: str
    position: int
    berth_id: str | None = None
    status: str
    active_ship_id: str | None = None


class TruckSnapshot(BaseModel):
    id: str
    state: str
    x: float
    job_id: str | None = None
    speed_factor: float = 1.0
    loaded: bool = False
    target_x: float = 0.0


class BlackboardJobSnapshot(BaseModel):
    job_id: str
    crane_id: str
    posted_step: int
    stale: bool = False
    claimed_by: str | None = None
    drop_block: str = "Y1"


class BlackboardEventSnapshot(BaseModel):
    type: str
    job_id: str
    crane_id: str
    truck_id: str | None = None
    step: int


class BlackboardSnapshot(BaseModel):
    open: list[BlackboardJobSnapshot] = Field(default_factory=list)
    events: list[BlackboardEventSnapshot] = Field(default_factory=list)


class RoadSegmentSnapshot(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_pos: float = Field(alias="from")
    to: float
    density: float


class RoadSnapshot(BaseModel):
    active_trucks: int = 0
    capacity: float = 20.0
    congestion: float = 0.0
    segments: list[RoadSegmentSnapshot] = Field(default_factory=list)


class YardSnapshot(BaseModel):
    block: str
    x: float
    fill: float
    capacity: int = 5000


class MessageSnapshot(BaseModel):
    id: str
    step: int
    performative: str
    sender: str
    receiver: str
    summary: str
    channel: str = "direct"
    kind: str = ""  # content "kind", e.g. "crane_moves", so the UI can filter routine reports


class EventSnapshot(BaseModel):
    type: str
    target: str = ""
    meta: dict[str, Any] = Field(default_factory=dict)


class DecisionSnapshot(BaseModel):
    agent: str
    type: str
    step: int
    options: list[dict[str, Any]]
    chosen: Any
    reason: str


class CaptionSnapshot(BaseModel):
    id: str
    step: int
    concept: str
    concept_label: str
    agents: list[str]
    text: str


class MetricsSnapshot(BaseModel):
    avg_wait_hours: float
    berth_utilisation: float
    throughput_moves_per_hour: float
    deadline_misses: int
    swap_count: int = 0
    crane_rebalance_count: int = 0
    road_congestion: float = 0.0


class StepSnapshot(BaseModel):
    step: int
    sim_time: str
    strategy: str
    scenario: str
    weather: WeatherSnapshot
    berths: list[BerthSnapshot]
    ships: list[ShipSnapshot]
    cranes: list[CraneSnapshot]
    trucks: list[TruckSnapshot] = Field(default_factory=list)
    blackboard: BlackboardSnapshot = Field(default_factory=BlackboardSnapshot)
    road: RoadSnapshot = Field(default_factory=RoadSnapshot)
    yard: list[YardSnapshot] = Field(default_factory=list)
    messages: list[MessageSnapshot] = Field(default_factory=list)
    events: list[EventSnapshot] = Field(default_factory=list)
    decisions: list[DecisionSnapshot] = Field(default_factory=list)
    captions: list[CaptionSnapshot] = Field(default_factory=list)
    metrics: MetricsSnapshot


def build_snapshot(model: PortModel, narrator: Narrator | None = None) -> StepSnapshot:
    """Convert the current PortModel state into a validated StepSnapshot."""
    step_num = model.current_step
    step_msgs = [
        MessageSnapshot(
            id=m["id"],
            step=m["step"],
            performative=m["performative"],
            sender=m["sender"],
            receiver=m["receiver"],
            summary=m["summary"],
            channel=m.get("channel", "direct"),
            kind=str(m["content"].get("kind", "")) if isinstance(m.get("content"), dict) else "",
        )
        for m in model.bus.messages_at_step(step_num)
    ]

    step_events = [
        EventSnapshot(
            type=str(ev.get("type", "")),
            target=str(ev.get("target", "")),
            meta={k: v for k, v in ev.items() if k not in ("type", "target")},
        )
        for ev in model.events_this_step
    ]
    for sw in model.swap_events_this_step:
        step_events.append(
            EventSnapshot(
                type="slot_swap",
                target=f"{sw['ship_a']}<->{sw['ship_b']}",
                meta=sw,
            )
        )

    step_decisions = [DecisionSnapshot(**d) for d in model.decisions_this_step]
    captions = (
        narrator.process_step(
            step=step_num,
            messages=model.bus.messages_at_step(step_num),
            events=model.events_this_step,
            decisions=model.decisions_this_step,
            swap_events=model.swap_events_this_step,
            rebalance_events=model.rebalance_events_this_step,
            weather_storm=model.weather.storm,
            road_congestion=compute_road_congestion(model),
        )
        if narrator is not None
        else []
    )

    berths = [
        BerthSnapshot(
            id=b.name,
            x=b.x,
            length_m=b.length_m,
            ship_id=b.active_ship_id,
        )
        for b in sorted(model.berth_agents.values(), key=lambda x: x.x)
    ]

    ships = [
        ShipSnapshot(
            id=s.name,
            ship_class=s.ship_class.value,
            state=s.state.value,
            berth_id=s.berth_id,
            moves_total=s.moves_total,
            moves_left=s.moves_left,
            eta_step=s.eta_step,
            deadline_step=s.departure_deadline,
            late=s.late,
            at_risk=s.at_risk,
            priority=s.priority,
            slot_start=s.slot_start,
            slot_finish=s.slot_finish,
        )
        for s in sorted(model.ship_agents.values(), key=lambda x: x.eta_step)
        if s.eta_step <= step_num + 72 or s.state.value != "at_sea"
    ]

    cranes = [
        CraneSnapshot(
            id=c.name,
            position=c.position,
            berth_id=c.assigned_berth,
            status=c.status.value,
            active_ship_id=c.assigned_ship,
        )
        for c in sorted(model.crane_agents.values(), key=lambda x: x.rail_index)
    ]

    trucks: list[TruckSnapshot] = []
    bb_snapshot = BlackboardSnapshot()
    road_snapshot = RoadSnapshot()
    yard_snapshots: list[YardSnapshot] = []

    if model.config.trucks.enabled:
        trucks = [
            TruckSnapshot(
                id=t.name,
                state=t.state.value,
                x=round(t.x, 4),
                job_id=t.current_job_id,
                speed_factor=round(t.speed_factor, 3),
                loaded=t.loaded,
                target_x=round(t.target_x, 4),
            )
            for t in sorted(model.truck_agents.values(), key=lambda x: x.name)
        ]
        if model.blackboard is not None:
            bb_snapshot = BlackboardSnapshot(
                open=[
                    BlackboardJobSnapshot(
                        job_id=j.job_id,
                        crane_id=j.crane_id,
                        posted_step=j.posted_step,
                        stale=j.stale,
                        claimed_by=j.claimed_by,
                        drop_block=j.drop_block,
                    )
                    for j in model.blackboard.open_jobs()
                ],
                events=[
                    BlackboardEventSnapshot(**ev)
                    for ev in model.blackboard.events_at_step(step_num)
                ],
            )
        if model.yard is not None:
            yard_snapshots = [
                YardSnapshot(
                    block=blk.block_id,
                    x=blk.x,
                    fill=round(blk.fill_ratio, 4),
                    capacity=blk.capacity,
                )
                for blk in model.yard.blocks
            ]
        active_trucks = sum(1 for t in model.truck_agents.values() if t.is_driving)
        cap = model.config.trucks.road_capacity
        segments = []
        for idx in range(4):
            seg_start = idx * 0.25
            seg_end = (idx + 1) * 0.25
            in_seg = sum(
                1
                for t in model.truck_agents.values()
                if t.is_driving and seg_start <= t.x <= seg_end
            )
            density = min(1.0, in_seg / max(1.0, cap / 4.0))
            segments.append(RoadSegmentSnapshot(from_pos=seg_start, to=seg_end, density=round(density, 3)))
        road_snapshot = RoadSnapshot(
            active_trucks=active_trucks,
            capacity=cap,
            congestion=round(compute_road_congestion(model), 3),
            segments=segments,
        )

    metrics = MetricsSnapshot(
        avg_wait_hours=round(compute_avg_wait_hours(model), 2),
        berth_utilisation=round(compute_berth_utilisation(model), 3),
        throughput_moves_per_hour=round(compute_throughput_moves_per_hour(model), 1),
        deadline_misses=compute_deadline_misses(model),
        swap_count=model.swap_count,
        crane_rebalance_count=model.crane_rebalance_count,
        road_congestion=round(compute_road_congestion(model), 3),
    )

    return StepSnapshot(
        step=step_num,
        sim_time=model.sim_time_str,
        strategy=model.strategy,
        scenario=model.config.name,
        weather=WeatherSnapshot(
            wind_kmh=round(model.weather.wind_kmh, 1),
            storm=model.weather.storm,
        ),
        berths=berths,
        ships=ships,
        cranes=cranes,
        trucks=trucks,
        blackboard=bb_snapshot,
        road=road_snapshot,
        yard=yard_snapshots,
        messages=step_msgs,
        events=step_events,
        decisions=step_decisions,
        captions=captions,
        metrics=metrics,
    )


def build_agent_detail(model: PortModel, agent_id: str) -> dict[str, Any] | None:
    """Build detailed beliefs, inbox/outbox, and decisions for the AgentInspector."""
    agent = model.bus.get_agent(agent_id)
    if agent is None:
        return None
    return {
        "id": agent.name,
        "role": agent.role.value,
        "agent_type": agent.agent_type.value,
        "goal": agent.goal,
        "suspended": agent.suspended,
        "beliefs": agent.beliefs,
        "inbox": list(agent.inbox_history)[-15:],
        "outbox": list(agent.outbox_history)[-15:],
        "decisions": [d.model_dump() for d in agent.decisions[-15:]],
    }
