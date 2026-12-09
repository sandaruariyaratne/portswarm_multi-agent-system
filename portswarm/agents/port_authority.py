"""Port Authority agent: directory facilitator, weather broadcaster, monitor, and tie-breaker."""

from __future__ import annotations

import logging
from typing import Any

from portswarm.agents.base import PortAgent
from portswarm.messaging.acl import Message, Performative
from portswarm.messaging.contract_net import sort_tie_break_key
from portswarm.ontology.port_ontology import (
    AgentRole,
    AgentType,
    SuspensionContent,
    TieBreakContent,
    WeatherInformContent,
)

logger = logging.getLogger(__name__)


class PortAuthorityAgent(PortAgent):
    """Message/coordinator agent for the PortSwarm MAS.

    Demonstrates the directory facilitator, broadcast weather dissemination,
    compliance monitoring (agent suspension), and dispute tie-breaking without
    ever performing centralised berth or crane scheduling.
    """

    def __init__(self, model) -> None:
        super().__init__(
            model=model,
            name="port-authority",
            role=AgentRole.COORDINATOR,
            agent_type=AgentType.COORDINATOR,
            goal="Maintain directory, broadcast weather, monitor deadlines, and break ties cleanly.",
        )
        self.beliefs["directory"] = {
            "berth": [],
            "crane": [],
            "ship": [],
            "truck": [],
        }
        self.beliefs["departures"] = []
        self.beliefs["missed_deadlines"] = {}
        self.beliefs["last_weather"] = None
        self.beliefs["suspended_agents"] = []
        # Track open reply_by expectations: {(conv_id, expected_agent): reply_by_step}
        self._watched_deadlines: dict[tuple[str, str], int] = {}

    def register_directory(self, category: str, agent_name: str) -> None:
        """Register an agent in the Port Authority yellow-pages directory."""
        bucket: list[str] = self.beliefs["directory"].setdefault(category, [])
        if agent_name not in bucket:
            bucket.append(agent_name)

    def deregister_directory(self, category: str, agent_name: str) -> None:
        """Remove an agent from the directory (e.g. a truck leaving the fleet)."""
        bucket: list[str] = self.beliefs["directory"].get(category, [])
        if agent_name in bucket:
            bucket.remove(agent_name)

    def lookup(self, category: str) -> list[str]:
        """Return registered agent names for a category (directory facilitator service)."""
        return list(self.beliefs["directory"].get(category, []))

    def watch_deadline(self, conversation_id: str, agent_name: str, reply_by: int) -> None:
        """Monitor whether an agent replies before `reply_by`."""
        self._watched_deadlines[(conversation_id, agent_name)] = reply_by

    def satisfy_deadline(self, conversation_id: str, agent_name: str) -> None:
        """Mark an expected reply as received on time."""
        self._watched_deadlines.pop((conversation_id, agent_name), None)

    def process_inbox(self, messages: list[Message]) -> None:
        for msg in messages:
            kind = msg.content.get("kind", "")
            if msg.performative == Performative.INFORM and kind == "register":
                cat = msg.content.get("category", "truck")
                self.register_directory(cat, msg.sender)
            elif msg.performative == Performative.INFORM and kind == "deregister":
                cat = msg.content.get("category", "truck")
                self.deregister_directory(cat, msg.sender)
            elif msg.performative == Performative.INFORM and kind == "ship_departed":
                self.beliefs["departures"].append(msg.content)
            elif msg.performative == Performative.REQUEST and kind == "tie_break_request":
                self._handle_tie_break(msg)
            elif msg.performative == Performative.REQUEST and kind == "directory_lookup":
                self._answer_lookup(msg)

    def _answer_lookup(self, msg: Message) -> None:
        """Directory facilitator service: reply with the agents registered in a category."""
        category = str(msg.content.get("category", ""))
        self.send(
            receiver=msg.sender,
            performative=Performative.INFORM,
            content={"kind": "directory", "category": category, "agents": self.lookup(category)},
            conversation_id=msg.conversation_id,
        )

    def _handle_tie_break(self, msg: Message) -> None:
        candidates: list[dict[str, Any]] = list(msg.content.get("candidates", []))
        if not candidates:
            return
        ranked = sorted(candidates, key=sort_tie_break_key)
        winner = ranked[0]["ship_id"]
        losers = [c["ship_id"] for c in ranked[1:]]
        berth_id = str(msg.content.get("berth_id", ""))

        self.record_decision(
            decision_type="tie_break",
            options=[
                {
                    "ship_id": c["ship_id"],
                    "priority": c.get("priority"),
                    "eta_step": c.get("eta_step"),
                }
                for c in ranked
            ],
            chosen=winner,
            reason="highest priority, earliest ETA",
        )

        payload = TieBreakContent(
            berth_id=berth_id,
            winner_ship_id=winner,
            loser_ship_ids=losers,
            reason="highest priority then earliest ETA",
        ).model_dump()
        self.send(
            receiver=msg.sender,
            performative=Performative.INFORM,
            content=payload,
            conversation_id=msg.conversation_id,
            in_reply_to=msg.sender,
        )

    def act(self) -> None:
        self._broadcast_weather_if_changed()
        self._check_monitored_deadlines()

    def _broadcast_weather_if_changed(self) -> None:
        weather = self.model.weather
        current = (round(weather.wind_kmh, 1), weather.storm)
        if self.beliefs["last_weather"] != current:
            self.beliefs["last_weather"] = current
            payload = WeatherInformContent(
                wind_kmh=weather.wind_kmh,
                storm=weather.storm,
            ).model_dump()
            self.broadcast(
                performative=Performative.INFORM,
                content=payload,
                conversation_id=f"weather-{self.current_step}",
            )

    def _watch_new_cfps(self) -> None:
        """Monitoring: read the messages delivered this step and expect a reply to every CFP."""
        for e in self.model.bus.messages_at_step(self.current_step):
            if e.get("performative") == Performative.CFP.value and e.get("reply_by") is not None:
                receiver = e.get("receiver")
                if receiver:
                    self.watch_deadline(str(e["conversation_id"]), str(receiver), int(e["reply_by"]) + 1)

    def _check_monitored_deadlines(self) -> None:
        self._watch_new_cfps()
        # Check bus log for any replies satisfying watched conversations
        if self._watched_deadlines:
            recent = self.model.bus.messages_at_step(self.current_step) + self.model.bus.messages_at_step(
                self.current_step - 1
            )
            replied = {(e["conversation_id"], e["sender"]) for e in recent}
            for key in list(self._watched_deadlines.keys()):
                if key in replied:
                    self._watched_deadlines.pop(key, None)

        expired = [
            (conv_id, agent_name)
            for (conv_id, agent_name), due in self._watched_deadlines.items()
            if self.current_step > due
        ]
        limit = self.model.config.monitor_timeout_limit
        for key in expired:
            self._watched_deadlines.pop(key, None)
            _, agent_name = key
            agent = self.model.bus.get_agent(agent_name)
            if agent is None or agent.suspended:
                continue
            misses = self.beliefs["missed_deadlines"].get(agent_name, 0) + 1
            self.beliefs["missed_deadlines"][agent_name] = misses
            if misses >= limit:
                self.suspend_agent(
                    agent_name,
                    reason=f"missed {misses} reply deadlines",
                )

    def suspend_agent(self, agent_name: str, reason: str) -> None:
        """Suspend an unresponsive/faulty agent and inform the community."""
        agent = self.model.bus.get_agent(agent_name)
        if agent is None or agent.suspended:
            return
        agent.suspended = True
        self.beliefs["suspended_agents"].append(agent_name)
        misses = self.beliefs["missed_deadlines"].get(agent_name, 0)
        self.record_decision(
            decision_type="agent_suspension",
            options=[{"agent_id": agent_name, "missed_deadlines": misses}],
            chosen=agent_name,
            reason=reason,
        )
        payload = SuspensionContent(
            agent_id=agent_name,
            missed_deadlines=misses,
            reason=reason,
        ).model_dump()
        self.broadcast(
            performative=Performative.INFORM,
            content=payload,
            conversation_id=f"suspend-{agent_name}-{self.current_step}",
        )
        logger.info("Port Authority suspended %s at step %d: %s", agent_name, self.current_step, reason)
