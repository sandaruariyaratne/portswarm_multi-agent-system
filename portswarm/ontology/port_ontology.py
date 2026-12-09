"""Shared PortSwarm ontology: domain concepts, specs, and message payload schemas."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field

ONTOLOGY_ID = "port-ontology-v1"


class ShipClass(str, Enum):
    MAINLINE = "mainline"
    FEEDER = "feeder"


class ShipState(str, Enum):
    AT_SEA = "at_sea"
    ANCHORAGE = "anchorage"
    BERTHING = "berthing"
    BERTHED = "berthed"
    DEPARTING = "departing"
    DEPARTED = "departed"


class CraneStatus(str, Enum):
    IDLE = "idle"
    MOVING = "moving"
    WORKING = "working"
    WAITING_FOR_TRUCK = "waiting_for_truck"
    FAILED = "failed"
    STOPPED_WEATHER = "stopped_weather"


class TruckState(str, Enum):
    IDLE = "idle"
    TO_PICKUP = "to_pickup"
    WAITING_AT_CRANE = "waiting_at_crane"
    LOADED = "loaded"
    UNLOADING = "unloading"
    RETURNING = "returning"
    JOINING = "joining"
    LEAVING = "leaving"


class AgentRole(str, Enum):
    REQUEST = "request"
    RESOURCE = "resource"
    COORDINATOR = "coordinator"


class AgentType(str, Enum):
    UTILITY_BASED = "utility-based"
    GOAL_BASED = "goal-based"
    MODEL_BASED_REFLEX = "model-based-reflex"
    COORDINATOR = "coordinator"


class WeatherState(BaseModel):
    """Shared weather ontology state."""

    wind_kmh: float = 15.0
    storm: bool = False


class BerthSpec(BaseModel):
    """Shared specification of a quay berth."""

    berth_id: str
    x: int
    length_m: float
    depth_m: float


class ShipSpec(BaseModel):
    """Shared specification of an arriving container vessel."""

    ship_id: str
    ship_class: ShipClass
    length_m: float
    draft_m: float
    moves: int
    max_cranes: int
    priority: int
    eta_step: int
    departure_deadline: int
    announce_step: int
    transshipment_links: list[str] = Field(default_factory=list)


class CraneSpec(BaseModel):
    """Shared specification of a quay crane."""

    crane_id: str
    position: int
    moves_per_hour: float


class ContainerJob(BaseModel):
    """Blackboard container haulage job (Phase 2)."""

    job_id: str
    crane_id: str
    berth_id: str
    ship_id: str
    container_id: str
    pickup_x: float
    drop_block: str
    drop_x: float
    posted_step: int
    claimed_by: str | None = None
    claimed_step: int | None = None
    completed_step: int | None = None
    stale: bool = False
    moves: int = 1
    picked_up_step: int | None = None
    cancelled: bool = False


class DecisionRecord(BaseModel):
    """Read-only record of an autonomous agent choice for visualisation and analysis."""

    agent: str
    type: str
    step: int
    options: list[dict[str, Any]]
    chosen: Any
    reason: str


# --- Typed ACL Message Payload Models ---


class BerthCFPContent(BaseModel):
    kind: Literal["berth_cfp"] = "berth_cfp"
    ship_id: str
    length_m: float
    draft_m: float
    moves: int
    eta_step: int
    deadline_step: int
    priority: int
    max_cranes: int
    min_cranes: int = 1
    relaxation_round: int = 0
    relaxed_deadline_step: int


class BerthProposeContent(BaseModel):
    kind: Literal["berth_propose"] = "berth_propose"
    berth_id: str
    ship_id: str
    start_step: int
    finish_step: int
    expected_cranes: int
    relaxation_round: int = 0


class BerthRefuseContent(BaseModel):
    kind: Literal["berth_refuse"] = "berth_refuse"
    berth_id: str
    ship_id: str
    reason: str
    relaxation_round: int = 0


class AcceptProposalContent(BaseModel):
    kind: Literal["accept_proposal"] = "accept_proposal"
    ship_id: str
    berth_id: str
    start_step: int
    finish_step: int
    priority: int
    eta_step: int


class RejectProposalContent(BaseModel):
    kind: Literal["reject_proposal"] = "reject_proposal"
    ship_id: str
    berth_id: str
    reason: str = "another proposal selected"


class BerthConfirmContent(BaseModel):
    kind: Literal["berth_confirm"] = "berth_confirm"
    berth_id: str
    ship_id: str
    start_step: int
    finish_step: int


class BerthFailureContent(BaseModel):
    kind: Literal["berth_failure"] = "berth_failure"
    berth_id: str
    ship_id: str
    reason: str


class SwapRequestContent(BaseModel):
    kind: Literal["swap_request"] = "swap_request"
    requester_id: str
    target_ship_id: str
    berth_id: str
    offered_start_step: int
    offered_finish_step: int
    requested_start_step: int
    requested_finish_step: int
    requester_priority: int


class SwapResponseContent(BaseModel):
    kind: Literal["swap_response"] = "swap_response"
    responder_id: str
    requester_id: str
    accepted: bool
    reason: str


class CraneRequestContent(BaseModel):
    kind: Literal["crane_request"] = "crane_request"
    berth_id: str
    berth_x: int
    ship_id: str
    cranes_needed: int
    max_cranes: int
    priority: int


class CraneProposeContent(BaseModel):
    kind: Literal["crane_propose"] = "crane_propose"
    crane_id: str
    berth_id: str
    distance: int
    current_position: int


class CraneAcceptContent(BaseModel):
    kind: Literal["crane_accept"] = "crane_accept"
    berth_id: str
    crane_id: str
    ship_id: str
    target_position: int


class CraneRejectContent(BaseModel):
    kind: Literal["crane_reject"] = "crane_reject"
    berth_id: str
    crane_id: str
    reason: str = "crane need satisfied"


class CraneReleaseContent(BaseModel):
    kind: Literal["crane_release"] = "crane_release"
    berth_id: str
    crane_id: str
    ship_id: str


class CraneFailureContent(BaseModel):
    kind: Literal["crane_failure"] = "crane_failure"
    crane_id: str
    berth_id: str
    repair_steps: int


class WeatherInformContent(BaseModel):
    kind: Literal["weather_inform"] = "weather_inform"
    wind_kmh: float
    storm: bool


class ShipStatusContent(BaseModel):
    kind: Literal["ship_berthed", "ship_departed"]
    ship_id: str
    berth_id: str
    step: int
    late: bool = False
    moves_completed: int = 0


class SuspensionContent(BaseModel):
    kind: Literal["agent_suspended"] = "agent_suspended"
    agent_id: str
    missed_deadlines: int
    reason: str


class TieBreakContent(BaseModel):
    kind: Literal["tie_break"] = "tie_break"
    berth_id: str
    winner_ship_id: str
    loser_ship_ids: list[str]
    reason: str


def summarize_content(content: dict[str, Any]) -> str:
    """Produce a concise human-readable summary string from an ACL message payload."""
    kind = content.get("kind", "")
    if kind == "berth_cfp":
        return (
            f"CFP {content.get('moves')} moves, ETA {content.get('eta_step')}, "
            f"round {content.get('relaxation_round', 0)}"
        )
    if kind == "berth_propose":
        return (
            f"slot {content.get('start_step')}–{content.get('finish_step')}, "
            f"{content.get('expected_cranes')} cranes"
        )
    if kind == "berth_refuse":
        return f"refused: {content.get('reason', 'infeasible')}"
    if kind == "accept_proposal":
        return f"accept slot at {content.get('berth_id')} ({content.get('start_step')})"
    if kind == "reject_proposal":
        return f"reject: {content.get('reason', 'not chosen')}"
    if kind == "berth_confirm":
        return f"confirmed {content.get('ship_id')} at {content.get('start_step')}"
    if kind == "berth_failure":
        return f"slot lost: {content.get('reason', 'conflict')}"
    if kind == "swap_request":
        return f"request slot swap at {content.get('berth_id')}"
    if kind == "swap_response":
        return "agreed to swap" if content.get("accepted") else f"refused swap: {content.get('reason')}"
    if kind == "crane_request":
        return f"need {content.get('cranes_needed')} cranes at {content.get('berth_id')}"
    if kind == "crane_propose":
        return f"can join, {content.get('distance')} pos away"
    if kind == "crane_accept":
        return f"assigned to {content.get('berth_id')} pos {content.get('target_position')}"
    if kind == "crane_release":
        return f"released from {content.get('berth_id')}"
    if kind == "crane_failure":
        return f"failed at {content.get('berth_id')} ({content.get('repair_steps')} steps)"
    if kind == "directory_lookup":
        return f"who are the {content.get('category')}s?"
    if kind == "directory":
        return f"{len(content.get('agents', []))} {content.get('category')}s registered"
    if kind == "berth_available":
        return f"{content.get('berth_id')} free now"
    if kind == "berth_ready":
        return f"berth ready from step {content.get('start_step', '?')}"
    if kind == "cancel_reservation":
        return f"cancel reservation ({content.get('reason', '')})"
    if kind == "crane_moves":
        return f"{content.get('moves')} moves done on {content.get('ship_id')}"
    if kind == "weather_inform":
        state = "STORM" if content.get("storm") else "clear"
        return f"weather {state}, wind {content.get('wind_kmh', 0):.0f} km/h"
    if kind == "ship_berthed":
        return f"berthed at {content.get('berth_id')}"
    if kind == "ship_departed":
        return f"departed {content.get('berth_id')}"
    if kind == "agent_suspended":
        return f"suspended {content.get('agent_id')}: {content.get('reason')}"
    if kind == "tie_break":
        return f"tie broken: {content.get('winner_ship_id')} wins {content.get('berth_id')}"
    return str(content)[:80]
