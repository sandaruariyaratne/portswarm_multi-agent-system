"""CLI entry point to run PortSwarm experiments across 30 seeds and export CSVs."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd

from portswarm.config import load_config
from portswarm.metrics.analysis import compute_butterfly_effect
from portswarm.metrics.collectors import summarize_run
from portswarm.model import PortModel

logger = logging.getLogger(__name__)


def run_experiment(
    config_path: str | Path,
    seeds: int = 30,
    output_dir: str | Path = "results",
) -> pd.DataFrame:
    """Run all configured strategies (or truck fleet sweep for E5) across `seeds` seeds."""
    cfg = load_config(config_path)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    base_seed = cfg.seed

    if cfg.name == "e5_truck_scaling":
        fleet_sizes = [10, 15, 20, 30, 40]
        for n_trucks in fleet_sizes:
            for offset in range(seeds):
                run_cfg = cfg.model_copy(deep=True)
                run_cfg.trucks.enabled = True
                run_cfg.trucks.count = n_trucks
                model = PortModel(config=run_cfg, strategy="mas", seed=base_seed + offset)
                model.run_for(run_cfg.duration_steps)
                row = summarize_run(model)
                row["fleet_size"] = n_trucks
                rows.append(row)
    else:
        strategies = ["mas"] if cfg.name == "e4_emergence" else ["mas", "fcfs"]
        calm_cfg = cfg.model_copy(update={"events": []}) if cfg.events else None
        for offset in range(seeds):
            s = base_seed + offset
            for strategy in strategies:
                model = PortModel(config=cfg, strategy=strategy, seed=s)  # type: ignore[arg-type]
                model.run_for(cfg.duration_steps)
                twin = None
                if calm_cfg is not None:
                    # Same seed and strategy without the disruption: reference for recovery_steps
                    twin = PortModel(config=calm_cfg, strategy=strategy, seed=s)  # type: ignore[arg-type]
                    twin.run_for(cfg.duration_steps)
                rows.append(summarize_run(model, twin))

    df = pd.DataFrame(rows)
    csv_file = out_path / f"{cfg.name}.csv"
    df.to_csv(csv_file, index=False)
    logger.info("Saved %d rows to %s", len(df), csv_file)

    group_cols = ["fleet_size"] if "fleet_size" in df.columns else ["strategy"]
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    numeric_cols = [c for c in numeric_cols if c not in ("seed", "fleet_size")]
    summary = df.groupby(group_cols)[numeric_cols].agg(["mean", "std"]).reset_index()
    summary.columns = [
        "_".join(col).strip("_") if isinstance(col, tuple) else col
        for col in summary.columns
    ]
    summary_file = out_path / f"{cfg.name}_summary.csv"
    summary.to_csv(summary_file, index=False)

    if cfg.name == "e3_storm_butterfly" and cfg.events:
        storm_ev = next((e for e in cfg.events if e.type == "storm"), None)
        if storm_ev is not None:
            no_storm_cfg = cfg.model_copy(update={"events": []})
            m_base = PortModel(config=no_storm_cfg, strategy="mas", seed=base_seed)
            m_storm = PortModel(config=cfg, strategy="mas", seed=base_seed)
            m_base.run_for(cfg.duration_steps)
            m_storm.run_for(cfg.duration_steps)
            bf = compute_butterfly_effect(
                m_base,
                m_storm,
                storm_start=storm_ev.step,
                storm_end=storm_ev.step + storm_ev.duration_steps,
            )
            (out_path / "e3_butterfly_curve.json").write_text(
                json.dumps(bf), encoding="utf-8"
            )
    return df


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Run PortSwarm experiment suite.")
    parser.add_argument("--config", required=True, help="Path to experiment YAML file")
    parser.add_argument("--seeds", type=int, default=30, help="Number of seeds per strategy")
    parser.add_argument("--out", default="results", help="Output directory for CSVs")
    args = parser.parse_args()
    run_experiment(args.config, seeds=args.seeds, output_dir=args.out)


if __name__ == "__main__":
    main()
