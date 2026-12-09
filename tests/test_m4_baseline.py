"""Tests for M4 – FCFS baseline, reproducibility, DataCollector metrics, and E1."""

from __future__ import annotations

from pathlib import Path

from portswarm.config import load_config
from portswarm.experiments.run_experiments import run_experiment
from portswarm.metrics.collectors import summarize_run
from portswarm.model import PortModel


def test_mas_and_fcfs_share_exact_ship_schedule_and_reproducibility() -> None:
    cfg = load_config("portswarm/experiments/e1_normal.yaml")
    m_mas_1 = PortModel(config=cfg, strategy="mas", seed=42)
    m_mas_2 = PortModel(config=cfg, strategy="mas", seed=42)
    m_fcfs = PortModel(config=cfg, strategy="fcfs", seed=42)

    assert m_mas_1.ship_specs == m_fcfs.ship_specs
    assert m_mas_1.ship_specs == m_mas_2.ship_specs

    m_mas_1.run_for(300)
    m_mas_2.run_for(300)
    m_fcfs.run_for(300)

    assert summarize_run(m_mas_1) == summarize_run(m_mas_2)
    assert len(m_mas_1.bus.log) > 0
    assert len(m_fcfs.bus.log) == 0

    df_mas = m_mas_1.datacollector.get_model_vars_dataframe()
    df_fcfs = m_fcfs.datacollector.get_model_vars_dataframe()
    assert len(df_mas) == 300
    assert len(df_fcfs) == 300


def test_run_experiment_writes_csvs(tmp_path: Path) -> None:
    df = run_experiment(
        "portswarm/experiments/e1_normal.yaml",
        seeds=2,
        output_dir=tmp_path,
    )
    assert len(df) == 4  # 2 seeds x 2 strategies
    assert (tmp_path / "e1_normal.csv").exists()
    assert (tmp_path / "e1_normal_summary.csv").exists()
