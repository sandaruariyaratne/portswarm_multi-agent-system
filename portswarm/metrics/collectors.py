"""Mesa DataCollector reporters and run-level metric summaries."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import mesa

from portswarm.ontology.port_ontology import CraneStatus, ShipState

if TYPE_CHECKING:
    from portswarm.model import PortModel


def compute_avg_wait_hours(model: PortModel) -> float:
    waits: list[int] = []
    for s in model.ship_agents.values():
        if s.berthed_step is not None:
            waits.append(max(0, s.berthed_step - s.eta_step))
        elif s.state == ShipState.ANCHORAGE:
            waits.append(max(0, model.current_step - s.eta_step))
    if not waits:
        return 0.0
    return (sum(waits) / len(waits)) * (model.config.step_minutes / 60.0)


def compute_max_wait_hours(model: PortModel) -> float:
    waits: list[int] = []
    for s in model.ship_agents.values():
        if s.berthed_step is not None:
            waits.append(max(0, s.berthed_step - s.eta_step))
        elif s.state == ShipState.ANCHORAGE:
            waits.append(max(0, model.current_step - s.eta_step))
    if not waits:
        return 0.0
    return max(waits) * (model.config.step_minutes / 60.0)


def compute_rolling_wait_hours(model: PortModel) -> float:
    """Current congestion: mean wait of ships berthed in the last window plus ships still waiting.

    Unlike ``avg_wait_hours`` (a run-long average that only drifts), this rises
    during a disruption and falls again afterwards, so recovery can be measured.
    """
    window = model.config.hours_to_steps(model.config.recovery_window_hours)
    now = model.current_step
    waits: list[int] = []
    for s in model.ship_agents.values():
        if s.berthed_step is not None and now - s.berthed_step < window:
            waits.append(max(0, s.berthed_step - s.eta_step))
        elif s.berthed_step is None and s.state == ShipState.ANCHORAGE:
            waits.append(max(0, now - s.eta_step))
    if not waits:
        return 0.0
    return (sum(waits) / len(waits)) * (model.config.step_minutes / 60.0)


def compute_berth_utilisation(model: PortModel) -> float:
    if model.current_step == 0 or not model.berth_agents:
        return 0.0
    return min(1.0, model.busy_berth_steps / (model.current_step * len(model.berth_agents)))


def compute_crane_idle_ratio(model: PortModel) -> float:
    avail = sum(c.available_steps for c in model.crane_agents.values())
    working = sum(c.working_steps for c in model.crane_agents.values())
    if avail == 0:
        return 0.0
    return max(0.0, min(1.0, (avail - working) / avail))


def compute_throughput_moves_per_hour(model: PortModel) -> float:
    hours = (model.current_step * model.config.step_minutes) / 60.0
    if hours <= 0:
        return 0.0
    total_moves = sum(s.moves_total - s.moves_left for s in model.ship_agents.values())
    return total_moves / hours


def compute_deadline_misses(model: PortModel) -> int:
    count = 0
    for s in model.ship_agents.values():
        if s.departed_step is not None and s.departed_step > s.departure_deadline:
            count += 1
        elif s.departed_step is None and s.state != ShipState.AT_SEA and model.current_step > s.departure_deadline:
            count += 1
    return count


def compute_deadline_miss_rate(model: PortModel) -> float:
    started = [
        s for s in model.ship_agents.values()
        if s.eta_step <= model.current_step or s.departed_step is not None
    ]
    if not started:
        return 0.0
    missed = sum(1 for s in started if s.late)
    return missed / len(started)


def compute_messages_per_move(model: PortModel) -> float:
    total_moves = sum(s.moves_total - s.moves_left for s in model.ship_agents.values())
    if total_moves == 0:
        return 0.0
    return len(model.bus.log) / total_moves


def compute_crane_wait_for_truck_ratio(model: PortModel) -> float:
    wait_steps = sum(c.waiting_truck_steps for c in model.crane_agents.values())
    work_steps = sum(c.working_steps for c in model.crane_agents.values())
    denom = wait_steps + work_steps
    return (wait_steps / denom) if denom > 0 else 0.0


def compute_road_congestion(model: PortModel) -> float:
    if not model.config.trucks.enabled or not model.truck_agents:
        return 0.0
    active = sum(1 for t in model.truck_agents.values() if t.is_driving)
    return active / max(1.0, model.config.trucks.road_capacity)


def build_datacollector() -> mesa.DataCollector:
    """Create the Mesa DataCollector with all Phase 1 and Phase 2 reporters."""
    return mesa.DataCollector(
        model_reporters={
            "avg_wait_hours": compute_avg_wait_hours,
            "max_wait_hours": compute_max_wait_hours,
            "rolling_wait_hours": compute_rolling_wait_hours,
            "berth_utilisation": compute_berth_utilisation,
            "crane_idle_ratio": compute_crane_idle_ratio,
            "throughput_moves_per_hour": compute_throughput_moves_per_hour,
            "deadline_miss_rate": compute_deadline_miss_rate,
            "deadline_misses": compute_deadline_misses,
            "messages_per_move": compute_messages_per_move,
            "swap_count": lambda m: m.swap_count,
            "crane_rebalance_count": lambda m: m.crane_rebalance_count,
            "crane_wait_for_truck_ratio": compute_crane_wait_for_truck_ratio,
            "road_congestion": compute_road_congestion,
        }
    )


def _rolling_series(model: PortModel):
    if model.datacollector is None:
        return None
    df = model.datacollector.get_model_vars_dataframe()
    if df.empty or "rolling_wait_hours" not in df.columns:
        return None
    return df["rolling_wait_hours"].reset_index(drop=True)


def compute_recovery_steps(model: PortModel, twin: PortModel | None = None) -> int:
    """Steps from the first disruption until congestion is back to normal.

    With ``twin`` (the same seed and strategy run without the disruption), the
    reference at each step is the twin's ``rolling_wait_hours``: this is the
    fair comparison, because the port's normal load changes during the week.
    Without a twin, the mean over the window before the event is used.
    "Back to normal" means within 10% of the reference, or 0.5 h, whichever is
    larger, at the first step after the disruption itself has ended (a crane is
    repaired, a storm passes). Returns 0 if the disruption never left that band,
    and the steps to the end of the run if it never returned (a censored value).
    """
    if not model.config.events:
        return 0
    series = _rolling_series(model)
    if series is None:
        return 0
    event_idx = min(e.step for e in model.config.events) - 1  # row i holds step i + 1
    if event_idx <= 0 or event_idx >= len(series):
        return 0
    twin_series = _rolling_series(twin) if twin is not None else None
    if twin_series is not None and len(twin_series) == len(series):
        reference = twin_series
    else:
        window = model.config.hours_to_steps(model.config.recovery_window_hours)
        baseline = float(series.iloc[max(0, event_idx - window) : event_idx].mean())
        reference = series * 0 + baseline
    band = (reference * 1.10).combine(reference + 0.5, max)
    excess = series - band

    def _event_end(e) -> int:
        if e.type == "crane_failure":
            return e.step + e.repair_steps
        if e.type == "storm":
            return e.step + e.duration_steps
        return e.step

    end_idx = min(len(series) - 1, max(_event_end(e) for e in model.config.events) - 1)
    window = model.config.hours_to_steps(model.config.recovery_window_hours)
    if float(excess.iloc[event_idx : min(len(series), end_idx + window)].max()) <= 0:
        return 0  # the disruption never pushed congestion out of the normal band
    # Count from the event until the first step after the disruption is over
    # at which congestion is back inside the band.
    for idx in range(end_idx, len(series)):
        if float(excess.iloc[idx]) <= 0:
            return idx - event_idx
    return len(series) - event_idx


def summarize_run(model: PortModel, twin: PortModel | None = None) -> dict[str, Any]:
    """Produce a complete run-level metric dictionary for CSV export.

    ``twin`` is an optional same-seed run without disruptions, used for ``recovery_steps``.
    """
    departed = [s for s in model.ship_agents.values() if s.state == ShipState.DEPARTED]
    total_moves = sum(s.moves_total - s.moves_left for s in model.ship_agents.values())

    truck_turnaround_min = 0.0
    truck_empty_ratio = 0.0
    bb_claim_delay = 0.0
    mean_road_congestion = 0.0

    if model.config.trucks.enabled and model.truck_agents:
        turnarounds = [
            dur
            for t in model.truck_agents.values()
            for dur in t.completed_turnaround_steps
        ]
        if turnarounds:
            truck_turnaround_min = (sum(turnarounds) / len(turnarounds)) * model.config.step_minutes
        empty_steps = sum(t.empty_travel_steps for t in model.truck_agents.values())
        total_travel = sum(t.empty_travel_steps + t.loaded_travel_steps for t in model.truck_agents.values())
        if total_travel > 0:
            truck_empty_ratio = empty_steps / total_travel
        if model.blackboard is not None and model.blackboard.claim_delays:
            bb_claim_delay = sum(model.blackboard.claim_delays) / len(model.blackboard.claim_delays)
        if model.datacollector is not None:
            df = model.datacollector.get_model_vars_dataframe()
            if "road_congestion" in df.columns and not df.empty:
                mean_road_congestion = float(df["road_congestion"].mean())

    return {
        "scenario": model.config.name,
        "strategy": model.strategy,
        "seed": model.config.seed,
        "steps": model.current_step,
        "ships_total": len(model.ship_agents),
        "ships_departed": len(departed),
        "total_moves": total_moves,
        "avg_wait_hours": round(compute_avg_wait_hours(model), 4),
        "max_wait_hours": round(compute_max_wait_hours(model), 4),
        "berth_utilisation": round(compute_berth_utilisation(model), 4),
        "crane_idle_ratio": round(compute_crane_idle_ratio(model), 4),
        "throughput_moves_per_hour": round(compute_throughput_moves_per_hour(model), 4),
        "deadline_miss_rate": round(compute_deadline_miss_rate(model), 4),
        "deadline_misses": compute_deadline_misses(model),
        "recovery_steps": compute_recovery_steps(model, twin),
        "messages_per_move": round(compute_messages_per_move(model), 4),
        "total_messages": len(model.bus.log),
        "swap_count": model.swap_count,
        "crane_rebalance_count": model.crane_rebalance_count,
        "berth_switch_count": model.berth_switch_count,
        "truck_count": len(model.truck_agents),
        "truck_turnaround_minutes": round(truck_turnaround_min, 4),
        "truck_empty_trip_ratio": round(truck_empty_ratio, 4),
        "crane_wait_for_truck_ratio": round(compute_crane_wait_for_truck_ratio(model), 4),
        "road_congestion": round(mean_road_congestion, 4),
        "blackboard_claim_delay_steps": round(bb_claim_delay, 4),
    }
