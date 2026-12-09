"""Base PortAgent class providing FIPA-ACL inbox handling, personal beliefs, and decision logging."""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING, Any

import mesa

from portswarm.messaging.acl import Message, Performative
from portswarm.ontology.port_ontology import (
    ONTOLOGY_ID,
    AgentRole,
    AgentType,
    DecisionRecord,
)

if TYPE_CHECKING:
    from portswarm.messaging.bus import MessageBus


class PortAgent(mesa.Agent):
    """Base agent for all PortSwarm actors.

    Demonstrates the autonomous agent abstraction: local personal ontology
    (``beliefs``), asynchronous message-based communication via ``inbox`` and
    ``MessageBus``, and transparent local decision recording.
    """

    def __init__(
        self,
        model: mesa.Model,
        name: str,
        role: AgentRole,
        agent_type: AgentType,
        goal: str = "",
    ) -> None:
        super().__init__(model)
        self.name: str = name
        self.role: AgentRole = role
        self.agent_type: AgentType = agent_type
        self.goal: str = goal
        self.inbox: list[Message] = []
        self.beliefs: dict[str, Any] = {}
        self.suspended: bool = False
        self.decisions: list[DecisionRecord] = []
        self.inbox_history: deque[dict[str, Any]] = deque(maxlen=40)
        self.outbox_history: deque[dict[str, Any]] = deque(maxlen=40)
        self._step_decisions: list[DecisionRecord] = []

        bus: MessageBus | None = getattr(model, "bus", None)
        if bus is not None:
            bus.register(self)

    @property
    def current_step(self) -> int:
        return int(getattr(self.model, "current_step", getattr(self.model, "steps", 0)))

    def send(
        self,
        receiver: str,
        performative: Performative,
        content: dict[str, Any],
        conversation_id: str,
        reply_by: int | None = None,
        in_reply_to: str | None = None,
    ) -> Message:
        """Send an ACL message to a specific receiver via the model's MessageBus."""
        msg = Message(
            performative=performative,
            sender=self.name,
            receiver=receiver,
            content=content,
            conversation_id=conversation_id,
            ontology=ONTOLOGY_ID,
            reply_by=reply_by,
            in_reply_to=in_reply_to,
            sent_at=self.current_step,
        )
        bus: MessageBus = self.model.bus
        bus.send(msg)
        self.outbox_history.append(
            {
                "step": self.current_step,
                "performative": performative.value,
                "receiver": receiver,
                "conversation_id": conversation_id,
                "content": content,
            }
        )
        return msg

    def broadcast(
        self,
        performative: Performative,
        content: dict[str, Any],
        conversation_id: str,
        to_type: type | None = None,
        reply_by: int | None = None,
    ) -> Message:
        """Broadcast an ACL message to all agents or all agents of ``to_type``."""
        msg = Message(
            performative=performative,
            sender=self.name,
            receiver=None,
            content=content,
            conversation_id=conversation_id,
            ontology=ONTOLOGY_ID,
            reply_by=reply_by,
            in_reply_to=None,
            sent_at=self.current_step,
        )
        bus: MessageBus = self.model.bus
        bus.broadcast(msg, to_type=to_type)
        self.outbox_history.append(
            {
                "step": self.current_step,
                "performative": performative.value,
                "receiver": to_type.__name__ if to_type else "all",
                "conversation_id": conversation_id,
                "content": content,
            }
        )
        return msg

    def record_decision(
        self,
        decision_type: str,
        options: list[dict[str, Any]],
        chosen: Any,
        reason: str,
    ) -> DecisionRecord:
        """Record a read-only local decision for the visualisation and report."""
        record = DecisionRecord(
            agent=self.name,
            type=decision_type,
            step=self.current_step,
            options=options,
            chosen=chosen,
            reason=reason,
        )
        self.decisions.append(record)
        self._step_decisions.append(record)
        return record

    def drain_step_decisions(self) -> list[DecisionRecord]:
        """Return and clear decisions made during the current step."""
        items = self._step_decisions
        self._step_decisions = []
        return items

    def step(self) -> None:
        """Process all messages in inbox first, then act."""
        if self.suspended:
            self.inbox.clear()
            return
        messages = list(self.inbox)
        self.inbox.clear()
        for msg in messages:
            self.inbox_history.append(
                {
                    "step": self.current_step,
                    "performative": msg.performative.value,
                    "sender": msg.sender,
                    "conversation_id": msg.conversation_id,
                    "content": msg.content,
                }
            )
        self.process_inbox(messages)
        self.act()

    def process_inbox(self, messages: list[Message]) -> None:
        """Handle incoming messages and update personal beliefs."""
        return None

    def act(self) -> None:
        """Perform autonomous step actions based on beliefs."""
        return None
