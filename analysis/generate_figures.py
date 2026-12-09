"""Generate statistical tables and publication charts in analysis/figures/ from results/."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from portswarm.config import load_config
from portswarm.metrics.analysis import mann_whitney_test, mean_ci_95
from portswarm.model import PortModel

RESULTS_DIR = Path("results")
FIGURES_DIR = Path("analysis/figures")


def build_statistical_table() -> pd.DataFrame:
    rows = []
    for exp in ("e1_normal", "e2_crane_failure", "e3_storm_butterfly"):
        path = RESULTS_DIR / f"{exp}.csv"
        if not path.exists():
            continue
        df = pd.read_csv(path)
        for metric in (
            "avg_wait_hours",
            "berth_utilisation",
            "throughput_moves_per_hour",
            "deadline_miss_rate",
            "recovery_steps",
            "crane_rebalance_count",
        ):
            mas_vals = df[df["strategy"] == "mas"][metric].tolist()
            fcfs_vals = df[df["strategy"] == "fcfs"][metric].tolist()
            m_mean, m_lo, m_hi = mean_ci_95(mas_vals)
            f_mean, f_lo, f_hi = mean_ci_95(fcfs_vals)
            u_stat, p_val = mann_whitney_test(mas_vals, fcfs_vals)
            rows.append(
                {
                    "experiment": exp,
                    "metric": metric,
                    "mas_mean": round(m_mean, 4),
                    "mas_ci_95": f"[{m_lo:.3f}, {m_hi:.3f}]",
                    "fcfs_mean": round(f_mean, 4),
                    "fcfs_ci_95": f"[{f_lo:.3f}, {f_hi:.3f}]",
                    "mann_whitney_u": round(u_stat, 1),
                    "p_value": round(p_val, 6),
                }
            )
    table = pd.DataFrame(rows)
    table.to_csv(RESULTS_DIR / "statistical_tests_e1_e3.csv", index=False)
    return table


def plot_e1_e3_comparison() -> None:
    sns.set_theme(style="whitegrid")
    exps = [("e1_normal", "E1 Normal"), ("e2_crane_failure", "E2 Crane Failure"), ("e3_storm_butterfly", "E3 Storm")]
    metrics = [
        ("avg_wait_hours", "Avg Wait Time (hours)"),
        ("throughput_moves_per_hour", "Throughput (moves/hour)"),
        ("deadline_miss_rate", "Deadline Miss Rate"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

    for ax, (m_key, m_label) in zip(axes, metrics):
        x = np.arange(len(exps))
        width = 0.34
        mas_means, mas_errs = [], []
        fcfs_means, fcfs_errs = [], []
        for exp_id, _ in exps:
            df = pd.read_csv(RESULTS_DIR / f"{exp_id}.csv")
            mm, mlo, mhi = mean_ci_95(df[df["strategy"] == "mas"][m_key].tolist())
            fm, flo, fhi = mean_ci_95(df[df["strategy"] == "fcfs"][m_key].tolist())
            mas_means.append(mm)
            mas_errs.append(mhi - mm)
            fcfs_means.append(fm)
            fcfs_errs.append(fhi - fm)

        ax.bar(x - width / 2, mas_means, width, yerr=mas_errs, capsize=4, label="PortSwarm (MAS)", color="#0284c7")
        ax.bar(x + width / 2, fcfs_means, width, yerr=fcfs_errs, capsize=4, label="FCFS Baseline", color="#64748b")
        ax.set_xticks(x)
        ax.set_xticklabels([lbl for _, lbl in exps], fontsize=9)
        ax.set_title(m_label, fontsize=11, fontweight="bold")
        ax.legend(fontsize=8)

    fig.suptitle("PortSwarm (MAS) vs. Centralised FCFS (30 seeds, 95% CI)", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "e1_e3_comparison.png", dpi=180)
    plt.close(fig)


def plot_e2_recovery() -> None:
    cfg = load_config("portswarm/experiments/e2_crane_failure.yaml")
    m_mas = PortModel(config=cfg, strategy="mas", seed=42)
    m_fcfs = PortModel(config=cfg, strategy="fcfs", seed=42)
    m_mas.run_for(cfg.duration_steps)
    m_fcfs.run_for(cfg.duration_steps)

    df_mas = m_mas.datacollector.get_model_vars_dataframe()
    df_fcfs = m_fcfs.datacollector.get_model_vars_dataframe()

    fig, ax = plt.subplots(figsize=(9, 4.2))
    steps = np.arange(1, len(df_mas) + 1)
    ax.plot(steps, df_mas["avg_wait_hours"], label="PortSwarm (MAS) — self-organising cranes", color="#0284c7", linewidth=2)
    ax.plot(steps, df_fcfs["avg_wait_hours"], label="FCFS Baseline — static cranes", color="#64748b", linewidth=2, linestyle="--")
    fails = [ev for ev in cfg.events if ev.type == "crane_failure"]
    if fails:
        start = min(ev.step for ev in fails)
        end = max(ev.step + ev.repair_steps for ev in fails)
        names = ", ".join(ev.crane_id or "random" for ev in fails)
        ax.axvspan(start, end, color="#fecaca", alpha=0.35, label=f"Crane failure window ({names})")
    ax.set_xlabel("Simulation Step (5 min/step)")
    ax.set_ylabel("Average Wait Time (hours)")
    ax.set_title("E2 Self-Organisation: Wait-Time Recovery After Crane Failures", fontweight="bold")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "e2_recovery.png", dpi=180)
    plt.close(fig)


def plot_e3_butterfly() -> None:
    bf_path = RESULTS_DIR / "e3_butterfly_curve.json"
    if not bf_path.exists():
        return
    bf = json.loads(bf_path.read_text(encoding="utf-8"))
    curve = pd.DataFrame(bf["divergence_curve"])

    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(curve["step"], curve["cumulative_divergence"], color="#4f46e5", linewidth=2.2)
    ax.axvspan(500, 572, color="#c7d2fe", alpha=0.45, label="6-hour storm window")
    ax.set_xlabel("Simulation Step")
    ax.set_ylabel("Cumulative Wait-Time Divergence (hours)")
    ax.set_title(
        f"E3 Butterfly Effect — Indirectly Affected Ships: {bf['indirectly_affected_count']} "
        f"(Total Shifted: {bf['total_affected_count']})",
        fontweight="bold",
    )
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "e3_butterfly_divergence.png", dpi=180)
    plt.close(fig)


def plot_e4_emergence() -> None:
    path = RESULTS_DIR / "e4_emergence.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    sns.histplot(df["crane_rebalance_count"], bins=10, ax=axes[0], color="#0d9488", kde=True)
    axes[0].set_title("E4: Cross-Berth Crane Rebalances per Week", fontweight="bold")
    axes[0].set_xlabel("Crane Rebalances")

    sns.histplot(df["swap_count"], bins=8, ax=axes[1], color="#9333ea")
    axes[1].set_title("E4: Emergent Berth Slot Swaps per Week", fontweight="bold")
    axes[1].set_xlabel("Slot Swaps")

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "e4_emergence.png", dpi=180)
    plt.close(fig)


def plot_e5_scaling() -> None:
    path = RESULTS_DIR / "e5_truck_scaling.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))

    grouped = df.groupby("fleet_size")
    fleets = sorted(df["fleet_size"].unique())

    for ax, col, title, color in [
        (axes[0], "throughput_moves_per_hour", "Throughput (moves/hour)", "#0284c7"),
        (axes[1], "truck_turnaround_minutes", "Truck Turnaround (min)", "#ea580c"),
        (axes[2], "road_congestion", "Mean Road Congestion", "#dc2626"),
    ]:
        means, errs = [], []
        for f in fleets:
            m, lo, hi = mean_ci_95(grouped.get_group(f)[col].tolist())
            means.append(m)
            errs.append(hi - m)
        ax.errorbar(fleets, means, yerr=errs, marker="o", linewidth=2, capsize=4, color=color)
        ax.set_xlabel("Truck Fleet Size (agents)")
        ax.set_title(title, fontweight="bold")

    fig.suptitle('E5 Truck Fleet Scaling: "More Agents != Better Performance"', fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "e5_truck_scaling.png", dpi=180)
    plt.close(fig)


def _berth_timeline(cfg, strategy: str, berth_id: str, start: int, end: int) -> list[tuple[str, int, int, bool]]:
    """Seed-42 run: (ship, from_step, to_step, working) segments for one berth.

    A segment is 'working' when the ship at the berth got any container moves in
    that step, so a ship stuck with no cranes shows up as one long stalled bar.
    """
    m = PortModel(config=cfg, strategy=strategy, seed=42)
    segs: list[list] = []
    prev_left: dict[str, int] = {}
    for t in range(1, end + 1):
        m.step()
        sid = m.berth_agents[berth_id].active_ship_id
        if sid is None:
            continue
        left = m.ship_agents[sid].moves_left
        working = prev_left.get(sid, left) > left
        prev_left[sid] = left
        if t < start:
            continue
        if segs and segs[-1][0] == sid and segs[-1][2] == t - 1 and segs[-1][3] == working:
            segs[-1][2] = t
        else:
            segs.append([sid, t, t, working])
    # Merge short idle flickers (< 1 h) inside a working stretch, as cranes hand over containers
    merged: list[list] = []
    for seg in segs:
        if merged and merged[-1][0] == seg[0] and merged[-1][2] == seg[1] - 1 and (
            not seg[3] and seg[2] - seg[1] < 12 or not merged[-1][3] and merged[-1][2] - merged[-1][1] < 12
        ):
            merged[-1][2] = seg[2]
            merged[-1][3] = merged[-1][3] or seg[3]
        else:
            merged.append(seg)
    return [tuple(x) for x in merged]


def plot_e2_berth3() -> None:
    """Self-organisation, seed 42: who works at berth-3 while both its cranes are broken."""
    cfg = load_config("portswarm/experiments/e2_crane_failure.yaml")
    fails = [ev for ev in cfg.events if ev.type == "crane_failure" and ev.crane_id in ("crane-07", "crane-08")]
    f_start = min(ev.step for ev in fails)
    f_end = max(ev.step + ev.repair_steps for ev in fails)
    start, end = 450, 1100

    fig, ax = plt.subplots(figsize=(10, 4.0))
    ax.axvspan(f_start, f_end, color="#fecaca", alpha=0.45, label="crane-07 & crane-08 broken (24 h)")
    rows = [("PortSwarm (MAS)", "mas", "#0284c7", 1), ("FCFS baseline", "fcfs", "#64748b", 0)]
    for label, strat, color, y in rows:
        for ship, a, b, working in _berth_timeline(cfg, strat, "berth-3", start, end):
            ax.barh(y, b - a + 1, left=a, height=0.5, color=color if working else "#dc2626", edgecolor="white")
            if b - a > 60:
                ax.text((a + b) / 2, y, ship, ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    ax.barh(0, 0, color="#dc2626", label="ship at berth, no container moves")
    ax.annotate(
        "crane-06 & crane-09 move in\nfrom neighbouring berths",
        xy=(852, 1.25), xytext=(700, 1.48), fontsize=9, color="#0f172a",
        arrowprops={"arrowstyle": "->", "color": "#0f172a"}, ha="center",
    )
    ax.set_yticks([0, 1], ["FCFS baseline", "PortSwarm (MAS)"])
    ax.set_xlim(start, end)
    ax.set_ylim(-0.6, 1.8)
    ax.set_xlabel("Simulation step (5 min/step)")
    ax.set_title("E2, seed 42: berth-3 while both of its cranes are broken", fontweight="bold")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, fontsize=9, frameon=False)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "e2_berth3_timeline.png", dpi=180)
    plt.close(fig)


def main() -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    table = build_statistical_table()
    print("=== Statistical Summary (E1-E3, 30 seeds) ===")
    print(table.to_string(index=False))
    plot_e1_e3_comparison()
    plot_e2_recovery()
    plot_e2_berth3()
    plot_e3_butterfly()
    plot_e4_emergence()
    plot_e5_scaling()
    print(f"Saved figures to {FIGURES_DIR}")


if __name__ == "__main__":
    main()
