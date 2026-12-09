"""Tests for M7 – Narrator recognises each episode type in demo_story.yaml."""

from __future__ import annotations

from portswarm.config import load_config
from portswarm.model import PortModel
from portswarm.server.narrator import Narrator
from portswarm.server.snapshot import build_snapshot


def test_demo_story_narrator_recognises_episodes() -> None:
    cfg = load_config("portswarm/experiments/demo_story.yaml")
    model = PortModel(config=cfg, strategy="mas", seed=cfg.seed)
    narrator = Narrator()

    seen_concepts: set[str] = set()
    for _ in range(cfg.duration_steps):
        model.step()
        snap = build_snapshot(model, narrator=narrator)
        for cap in snap.captions:
            seen_concepts.add(cap.concept)

    assert "contract_net" in seen_concepts
    assert "self_organisation" in seen_concepts or "self_organisation_trigger" in seen_concepts
    assert "storm_onset" in seen_concepts
    assert len(cfg.story_chapters) >= 5
