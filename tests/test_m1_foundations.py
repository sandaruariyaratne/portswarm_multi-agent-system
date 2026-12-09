"""Tests for M1 – Foundations: config, ontology, ACL, MessageBus, PortAgent."""

from __future__ import annotations

import mesa

from portswarm.agents.base import PortAgent
from portswarm.config import ScenarioConfig
from portswarm.messaging.acl import Message, Performative
from portswarm.messaging.bus import MessageBus
from portswarm.ontology.port_ontology import (
    ONTOLOGY_ID,
    AgentRole,
    AgentType,
    BerthCFPContent,
)


class _DummyModel(mesa.Model):
    def __init__(self, seed: int = 42) -> None:
        super().__init__(rng=seed)
        self.bus = MessageBus()
        self.current_step = 0

    def step(self) -> None:
        self.current_step += 1
        self.bus.deliver(self.current_step)
        self.agents.shuffle_do("step")


class _EchoAgent(PortAgent):
    def __init__(self, model: _DummyModel, name: str) -> None:
        super().__init__(
            model=model,
            name=name,
            role=AgentRole.REQUEST,
            agent_type=AgentType.GOAL_BASED,
            goal="echo messages",
        )
        self.received: list[Message] = []

    def process_inbox(self, messages: list[Message]) -> None:
        self.received.extend(messages)


class _OtherAgent(PortAgent):
    def __init__(self, model: _DummyModel, name: str) -> None:
        super().__init__(
            model=model,
            name=name,
            role=AgentRole.RESOURCE,
            agent_type=AgentType.MODEL_BASED_REFLEX,
            goal="receive typed broadcasts",
        )
        self.received: list[Message] = []

    def process_inbox(self, messages: list[Message]) -> None:
        self.received.extend(messages)


def test_config_defaults_and_time_conversion() -> None:
    cfg = ScenarioConfig()
    assert cfg.step_minutes == 5
    assert cfg.duration_steps == 2016
    assert len(cfg.berths) == 6
    assert len(cfg.cranes) == 16
    assert cfg.hours_to_steps(6.0) == 72


def test_message_delivery_timing_next_step() -> None:
    model = _DummyModel(seed=1)
    a1 = _EchoAgent(model, "ship-001")
    a2 = _EchoAgent(model, "berth-1")

    a1.send(
        receiver="berth-1",
        performative=Performative.CFP,
        content={"kind": "berth_cfp", "moves": 500, "eta_step": 10},
        conversation_id="conv-1",
    )
    # Not delivered during step 0 before deliver(1)
    assert len(a2.inbox) == 0
    assert len(model.bus.log) == 0

    model.step()  # delivers at step 1 and runs agent step
    assert len(a2.received) == 1
    assert a2.received[0].performative == Performative.CFP
    assert a2.received[0].sent_at == 0
    assert a2.received[0].ontology == ONTOLOGY_ID
    assert len(model.bus.log) == 1
    assert model.bus.log[0]["status"] == "delivered"
    assert model.bus.log[0]["step"] == 1


def test_broadcast_and_typed_broadcast() -> None:
    model = _DummyModel(seed=2)
    sender = _EchoAgent(model, "ship-001")
    e2 = _EchoAgent(model, "ship-002")
    o1 = _OtherAgent(model, "berth-1")
    o2 = _OtherAgent(model, "berth-2")

    sender.broadcast(
        performative=Performative.CFP,
        content={"kind": "berth_cfp", "moves": 400, "eta_step": 5},
        conversation_id="conv-bc",
        to_type=_OtherAgent,
    )
    model.step()

    assert len(e2.received) == 0
    assert len(sender.received) == 0
    assert len(o1.received) == 1
    assert len(o2.received) == 1
    assert len(model.bus.log) == 2
    assert all(entry["channel"] == "broadcast" for entry in model.bus.log)


def test_suspended_agent_drops_messages_and_logs_undeliverable() -> None:
    model = _DummyModel(seed=3)
    sender = _EchoAgent(model, "ship-001")
    target = _OtherAgent(model, "berth-1")
    target.suspended = True

    sender.send(
        receiver="berth-1",
        performative=Performative.REQUEST,
        content={"kind": "crane_request", "cranes_needed": 2, "berth_id": "berth-1"},
        conversation_id="conv-susp",
    )
    model.step()

    assert len(target.received) == 0
    assert len(target.inbox) == 0
    assert len(model.bus.log) == 1
    assert model.bus.log[0]["status"] == "undeliverable"


def test_ontology_validation_and_decision_recording() -> None:
    payload = BerthCFPContent(
        ship_id="ship-001",
        length_m=320.0,
        draft_m=14.5,
        moves=1800,
        eta_step=12,
        deadline_step=444,
        priority=2,
        max_cranes=4,
        relaxed_deadline_step=444,
    ).model_dump()
    assert payload["kind"] == "berth_cfp"

    model = _DummyModel(seed=4)
    ag = _EchoAgent(model, "ship-001")
    rec = ag.record_decision(
        decision_type="berth_choice",
        options=[{"berth_id": "berth-1", "utility": -1.2}],
        chosen="berth-1",
        reason="best utility",
    )
    assert rec.agent == "ship-001"
    assert len(ag.decisions) == 1
    assert len(ag.drain_step_decisions()) == 1
    assert len(ag.drain_step_decisions()) == 0
