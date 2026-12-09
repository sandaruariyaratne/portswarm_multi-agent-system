"""Narrator: turns live simulation messages, events, and decisions into concept-tagged captions."""

from __future__ import annotations

from typing import Any

from portswarm.server.snapshot import CaptionSnapshot


class Narrator:
    """Recognises MAS episodes from real messages, events, and decisions."""

    def __init__(self) -> None:
        self._cap_counter: int = 0
        self._last_failed_crane: tuple[int, str, str] | None = None  # (step, crane_id, berth_id)
        self._storm_active_since: int | None = None
        self._storm_ended_step: int | None = None
        self._high_congestion_notified: bool = False
        self._cooldown: dict[str, int] = {}

    def _emit(
        self,
        step: int,
        concept: str,
        concept_label: str,
        agents: list[str],
        text: str,
        cooldown_steps: int = 8,
    ) -> CaptionSnapshot | None:
        last = self._cooldown.get(concept, -999)
        if step - last < cooldown_steps:
            return None
        self._cooldown[concept] = step
        self._cap_counter += 1
        return CaptionSnapshot(
            id=f"cap-{self._cap_counter}",
            step=step,
            concept=concept,
            concept_label=concept_label,
            agents=agents,
            text=text,
        )

    def process_step(
        self,
        step: int,
        messages: list[dict[str, Any]],
        events: list[dict[str, Any]],
        decisions: list[dict[str, Any]],
        swap_events: list[dict[str, Any]] | None = None,
        rebalance_events: list[dict[str, Any]] | None = None,
        weather_storm: bool = False,
        road_congestion: float = 0.0,
    ) -> list[CaptionSnapshot]:
        captions: list[CaptionSnapshot] = []

        # 1. Self-organisation: crane failure -> berth asks for help -> neighbour crane joins
        for ev in events:
            if ev.get("type") == "crane_failure":
                target = str(ev.get("target", ""))
                self._last_failed_crane = (step, target, "")
                cap = self._emit(
                    step,
                    "self_organisation_trigger",
                    "Self-organisation",
                    [target],
                    f"{target} failed -> neighbouring cranes alerted to rebalance",
                    cooldown_steps=4,
                )
                if cap:
                    captions.append(cap)
            elif ev.get("type") == "storm":
                self._storm_active_since = step
                delayed = ev.get("delayed_ships", [])
                cap = self._emit(
                    step,
                    "storm_onset",
                    "Butterfly effect",
                    delayed[:4],
                    f"Storm halted cranes and delayed {len(delayed)} ships at sea",
                    cooldown_steps=10,
                )
                if cap:
                    captions.append(cap)
            elif ev.get("type") == "storm_end":
                self._storm_ended_step = step
            elif ev.get("type") in ("truck_join", "truck_leave"):
                truck_id = str(ev.get("target", ""))
                action = "joined" if ev.get("type") == "truck_join" else "left"
                cap = self._emit(
                    step,
                    "loosely_coupled_mas",
                    "Loosely coupled MAS",
                    [truck_id],
                    f"{truck_id} {action} the fleet; remaining agents adapt automatically",
                    cooldown_steps=3,
                )
                if cap:
                    captions.append(cap)

        if rebalance_events:
            for rb in rebalance_events:
                c_id = rb["crane_id"]
                b_id = rb["berth_id"]
                agents = [c_id, b_id]
                if self._last_failed_crane and step - self._last_failed_crane[0] <= 25:
                    failed_c = self._last_failed_crane[1]
                    agents = [failed_c, b_id, c_id]
                    txt = f"{failed_c} failed -> {b_id} asked for help -> {c_id} rebalanced"
                else:
                    txt = f"{b_id} needed cranes -> {c_id} slid along rail to help"
                cap = self._emit(
                    step,
                    "self_organisation",
                    "Self-organisation",
                    agents,
                    txt,
                    cooldown_steps=6,
                )
                if cap:
                    captions.append(cap)

        # 2. Emergent slot swaps
        if swap_events:
            for sw in swap_events:
                cap = self._emit(
                    step,
                    "emergent_behaviour",
                    "Emergent behaviour",
                    [sw["ship_a"], sw["ship_b"], sw["berth_id"]],
                    f"{sw['ship_a']} and {sw['ship_b']} negotiated a berth slot swap at {sw['berth_id']}",
                    cooldown_steps=2,
                )
                if cap:
                    captions.append(cap)

        # 3. Decisions: Contract-Net berth choice & constraint relaxation
        for dec in decisions:
            if dec["type"] == "constraint_relaxation":
                cap = self._emit(
                    step,
                    "constraint_relaxation",
                    "Negotiation (constraint relaxation)",
                    [dec["agent"]],
                    f"{dec['agent']} relaxed its deadline constraint and started a new CFP round",
                    cooldown_steps=6,
                )
                if cap:
                    captions.append(cap)
            elif dec["type"] == "berth_choice":
                chosen = str(dec["chosen"])
                cap = self._emit(
                    step,
                    "contract_net",
                    "Communication / Contract-Net",
                    [dec["agent"], chosen],
                    f"{dec['agent']} evaluated {len(dec['options'])} proposals and accepted {chosen}",
                    cooldown_steps=12,
                )
                if cap:
                    captions.append(cap)
            elif dec["type"] == "agent_suspension":
                suspended_id = str(dec["chosen"])
                cap = self._emit(
                    step,
                    "coordination_monitoring",
                    "Coordination (monitoring)",
                    ["port-authority", suspended_id],
                    f"port-authority suspended unresponsive {suspended_id}",
                    cooldown_steps=2,
                )
                if cap:
                    captions.append(cap)

        # 4. Butterfly effect post-storm ripple
        if (
            self._storm_ended_step is not None
            and not weather_storm
            and 5 <= step - self._storm_ended_step <= 40
        ):
            delayed_msgs = [
                m for m in messages if m.get("performative") == "cfp"
            ]
            if delayed_msgs:
                ship_id = delayed_msgs[0]["sender"]
                cap = self._emit(
                    step,
                    "butterfly_effect",
                    "Butterfly effect",
                    [ship_id],
                    f"Post-storm queue ripple: {ship_id} negotiating under shifted berth windows",
                    cooldown_steps=25,
                )
                if cap:
                    captions.append(cap)

        # 5. Phase 2 Blackboard & Congestion episodes
        bb_claims = [
            m
            for m in messages
            if m.get("channel") == "blackboard" and m.get("performative") == "claim"
        ]
        if bb_claims:
            m = bb_claims[0]
            cap = self._emit(
                step,
                "blackboard_communication",
                "Blackboard communication",
                [m["sender"], m["receiver"]],
                f"{m['sender']} claimed blackboard job posted by {m['receiver']}",
                cooldown_steps=15,
            )
            if cap:
                captions.append(cap)

        if road_congestion >= 0.85 and not self._high_congestion_notified:
            self._high_congestion_notified = True
            cap = self._emit(
                step,
                "more_agents_not_better",
                "More agents != better performance",
                [],
                f"Road congestion reached {int(road_congestion * 100)}%: trucks slowing down, cranes waiting",
                cooldown_steps=20,
            )
            if cap:
                captions.append(cap)
        elif road_congestion < 0.6:
            self._high_congestion_notified = False

        return captions
