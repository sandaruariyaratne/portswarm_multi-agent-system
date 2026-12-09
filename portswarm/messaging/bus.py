"""Deterministic step-delayed MessageBus with full logging and broadcast support."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from portswarm.messaging.acl import Message
from portswarm.ontology.port_ontology import summarize_content

if TYPE_CHECKING:
    from portswarm.agents.base import PortAgent

logger = logging.getLogger(__name__)


@dataclass
class _QueuedItem:
    msg: Message
    to_type: type | None = None


class MessageBus:
    """Delivers messages sent in step t at the start of step t+1 and logs every event."""

    def __init__(self) -> None:
        self._agents: dict[str, PortAgent] = {}
        self._queue: list[_QueuedItem] = []
        self.log: list[dict[str, Any]] = []
        self._by_step: dict[int, list[dict[str, Any]]] = {}
        self._msg_counter: int = 0

    def register(self, agent: PortAgent) -> None:
        """Register an agent so it can send and receive messages."""
        self._agents[agent.name] = agent

    def unregister(self, name: str) -> None:
        """Deregister an agent (e.g. a truck leaving the fleet)."""
        self._agents.pop(name, None)

    def get_agent(self, name: str) -> PortAgent | None:
        return self._agents.get(name)

    def agents_of_type(self, agent_type: type) -> list[PortAgent]:
        return [ag for ag in self._agents.values() if isinstance(ag, agent_type)]

    def send(self, msg: Message) -> None:
        """Queue a point-to-point (or broadcast if receiver is None) message for next step."""
        self._queue.append(_QueuedItem(msg=msg, to_type=None))

    def broadcast(self, msg: Message, to_type: type | None = None) -> None:
        """Queue a broadcast message to all registered agents (or those of `to_type`)."""
        broadcast_msg = Message(
            performative=msg.performative,
            sender=msg.sender,
            receiver=None,
            content=msg.content,
            conversation_id=msg.conversation_id,
            ontology=msg.ontology,
            reply_by=msg.reply_by,
            in_reply_to=msg.in_reply_to,
            sent_at=msg.sent_at,
        )
        self._queue.append(_QueuedItem(msg=broadcast_msg, to_type=to_type))

    def deliver(self, step: int) -> list[dict[str, Any]]:
        """Deliver all queued messages into recipient inboxes at the start of `step`.

        Returns the log entries created during this delivery step.
        """
        batch = self._queue
        self._queue = []
        step_entries: list[dict[str, Any]] = []

        for item in batch:
            msg = item.msg
            if msg.receiver is not None:
                entry = self._deliver_single(msg, msg.receiver, step, channel="direct")
                step_entries.append(entry)
            else:
                targets = [
                    ag
                    for ag in self._agents.values()
                    if ag.name != msg.sender
                    and (item.to_type is None or isinstance(ag, item.to_type))
                ]
                if not targets:
                    entry = self._record_log(
                        msg=msg,
                        receiver="broadcast",
                        step=step,
                        status="undeliverable",
                        channel="broadcast",
                    )
                    step_entries.append(entry)
                else:
                    for target in targets:
                        concrete = Message(
                            performative=msg.performative,
                            sender=msg.sender,
                            receiver=target.name,
                            content=msg.content,
                            conversation_id=msg.conversation_id,
                            ontology=msg.ontology,
                            reply_by=msg.reply_by,
                            in_reply_to=msg.in_reply_to,
                            sent_at=msg.sent_at,
                        )
                        entry = self._deliver_single(
                            concrete, target.name, step, channel="broadcast"
                        )
                        step_entries.append(entry)

        return step_entries

    def _deliver_single(
        self, msg: Message, receiver_name: str, step: int, channel: str
    ) -> dict[str, Any]:
        target = self._agents.get(receiver_name)
        if target is None or target.suspended:
            status = "undeliverable"
            logger.debug(
                "Dropped message %s -> %s (%s) at step %d",
                msg.sender,
                receiver_name,
                status,
                step,
            )
        else:
            status = "delivered"
            target.inbox.append(msg)

        return self._record_log(
            msg=msg,
            receiver=receiver_name,
            step=step,
            status=status,
            channel=channel,
        )

    def _record_log(
        self,
        msg: Message,
        receiver: str,
        step: int,
        status: str,
        channel: str,
    ) -> dict[str, Any]:
        self._msg_counter += 1
        entry = {
            "id": f"m-{self._msg_counter}",
            "step": step,
            "sent_at": msg.sent_at,
            "channel": channel,
            "performative": msg.performative.value,
            "sender": msg.sender,
            "receiver": receiver,
            "conversation_id": msg.conversation_id,
            "ontology": msg.ontology,
            "reply_by": msg.reply_by,
            "in_reply_to": msg.in_reply_to,
            "status": status,
            "summary": summarize_content(msg.content),
            "content": msg.content,
        }
        self.log.append(entry)
        self._by_step.setdefault(step, []).append(entry)
        return entry

    def log_blackboard_event(
        self,
        step: int,
        event_type: str,
        sender: str,
        receiver: str,
        job_id: str,
        summary: str,
        content: dict[str, Any],
    ) -> dict[str, Any]:
        """Log a Phase 2 blackboard event on the MessageBus log."""
        self._msg_counter += 1
        entry = {
            "id": f"m-{self._msg_counter}",
            "step": step,
            "sent_at": step,
            "channel": "blackboard",
            "performative": event_type,
            "sender": sender,
            "receiver": receiver,
            "conversation_id": f"bb-{job_id}",
            "ontology": "port-ontology-v1",
            "reply_by": None,
            "in_reply_to": None,
            "status": "delivered",
            "summary": summary,
            "content": content,
        }
        self.log.append(entry)
        self._by_step.setdefault(step, []).append(entry)
        return entry

    def messages_at_step(self, step: int) -> list[dict[str, Any]]:
        """Return all message log entries recorded at `step`."""
        return self._by_step.get(step, [])
