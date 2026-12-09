"""Statistical analysis, confidence intervals, and butterfly-effect measurement."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np
from scipy import stats

if TYPE_CHECKING:
    from portswarm.model import PortModel


def mean_ci_95(values: list[float] | np.ndarray) -> tuple[float, float, float]:
    """Return (mean, ci_low, ci_high) using Student's t 95% confidence interval."""
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        return 0.0, 0.0, 0.0
    mean = float(np.mean(arr))
    if arr.size == 1 or float(np.std(arr, ddof=1)) == 0.0:
        return mean, mean, mean
    sem = float(stats.sem(arr))
    margin = float(sem * stats.t.ppf(0.975, df=arr.size - 1))
    return mean, mean - margin, mean + margin


def mann_whitney_test(
    group_a: list[float] | np.ndarray,
    group_b: list[float] | np.ndarray,
) -> tuple[float, float]:
    """Run two-sided Mann-Whitney U test and return (statistic, p_value)."""
    a = np.asarray(group_a, dtype=float)
    b = np.asarray(group_b, dtype=float)
    if a.size == 0 or b.size == 0:
        return 0.0, 1.0
    if np.all(a == a[0]) and np.all(b == b[0]) and a[0] == b[0]:
        return 0.0, 1.0
    res = stats.mannwhitneyu(a, b, alternative="two-sided")
    return float(res.statistic), float(res.pvalue)


def compute_butterfly_effect(
    baseline_model: PortModel,
    storm_model: PortModel,
    storm_start: int,
    storm_end: int,
) -> dict[str, Any]:
    """Compare paired no-storm vs. storm runs with identical seed and initial ships.

    Computes per-ship departure divergence, ``indirectly_affected_ships`` (ships
    whose departure shifted even though they arrived after the storm ended and
    were never berthed or waiting during the storm), and the step-by-step
    cumulative divergence curve of total waiting time.
    """
    horizon = max(baseline_model.current_step, storm_model.current_step)
    per_ship_diffs: list[dict[str, Any]] = []
    indirectly_affected: list[str] = []

    for ship_id, base_ship in baseline_model.ship_agents.items():
        storm_ship = storm_model.ship_agents.get(ship_id)
        if storm_ship is None:
            continue
        base_dep = base_ship.departed_step if base_ship.departed_step is not None else horizon
        storm_dep = storm_ship.departed_step if storm_ship.departed_step is not None else horizon
        diff = abs(storm_dep - base_dep)

        # Indirectly affected: not at sea/anchorage/berthed during the storm window
        was_active_during_storm = base_ship.eta_step <= storm_end and base_dep >= storm_start
        is_indirect = (not was_active_during_storm) and (diff > 0)
        if is_indirect:
            indirectly_affected.append(ship_id)

        per_ship_diffs.append(
            {
                "ship_id": ship_id,
                "eta_step": base_ship.eta_step,
                "baseline_departure": base_dep,
                "storm_departure": storm_dep,
                "departure_diff_steps": diff,
                "indirectly_affected": is_indirect,
            }
        )

    df_base = baseline_model.datacollector.get_model_vars_dataframe()
    df_storm = storm_model.datacollector.get_model_vars_dataframe()
    n_steps = min(len(df_base), len(df_storm))
    divergence_curve: list[dict[str, float]] = []
    cum_diff = 0.0
    for idx in range(n_steps):
        w_base = float(df_base["avg_wait_hours"].iloc[idx])
        w_storm = float(df_storm["avg_wait_hours"].iloc[idx])
        step_diff = abs(w_storm - w_base)
        cum_diff += step_diff
        divergence_curve.append(
            {
                "step": idx + 1,
                "instant_wait_diff_hours": round(step_diff, 4),
                "cumulative_divergence": round(cum_diff, 4),
            }
        )

    return {
        "per_ship_diffs": per_ship_diffs,
        "indirectly_affected_ships": indirectly_affected,
        "indirectly_affected_count": len(indirectly_affected),
        "total_affected_count": sum(1 for p in per_ship_diffs if p["departure_diff_steps"] > 0),
        "mean_departure_diff_steps": (
            sum(p["departure_diff_steps"] for p in per_ship_diffs) / max(1, len(per_ship_diffs))
        ),
        "max_cumulative_divergence": round(cum_diff, 4),
        "divergence_curve": divergence_curve,
    }
