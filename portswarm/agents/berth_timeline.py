"""Berth timeline upkeep: learn real crane numbers, repack slots, and tell subscribed ships.

Kept apart from ``berth.py`` so the BerthAgent class stays small. Everything
here uses only the berth's own beliefs and messages it has received.
"""

from __future__ import annotations

from typing import Any

from portswarm.messaging.acl import Message, Performative


class BerthTimelineMixin:
    """Keeps a berth's reservation timeline realistic as conditions change.

    Demonstrates a goal-based agent revising its own plan: the berth learns how
    many cranes it actually attracts, pushes later slots back when the ship at
    the quay overruns, informs the ships affected, and announces when it is
    free to ships that subscribed (FIPA SUBSCRIBE) for availability.
    """

    def _init_timeline(self) -> None:
        self.beliefs["crane_estimate"] = None  # learned average cranes per served ship
        self.beliefs["subscribers"] = {}  # ship_id -> {"length_m", "draft_m"}
        self._svc_crane_steps: int = 0
        self._svc_steps: int = 0
        self._idle_since: int | None = None

    # ----- learning how many cranes this berth really gets -----
    def _effective_cranes(self, expected_cranes: int) -> float:
        est = self.beliefs.get("crane_estimate")
        if est is None:
            return float(expected_cranes)
        return max(1.0, min(float(expected_cranes), float(est)))

    def _track_service(self) -> None:
        if self.active_ship_id is not None and not self.beliefs.get("storm", False):
            self._svc_steps += 1
            self._svc_crane_steps += len(self.assigned_cranes)

    def _learn_from_departure(self) -> None:
        if self._svc_steps <= 0:
            return
        observed = self._svc_crane_steps / self._svc_steps
        old = self.beliefs.get("crane_estimate")
        self.beliefs["crane_estimate"] = round(observed if old is None else 0.5 * old + 0.5 * observed, 3)
        self._svc_steps = 0
        self._svc_crane_steps = 0

    # ----- keeping the timeline honest -----
    def _repack_timeline(self) -> None:
        """Push reservations back if the ship at the quay overruns; inform ships that slip."""
        now = self.current_step
        gain = self.model.config.rebid_min_gain_steps
        prev_finish: int | None = None
        for res in sorted(self.reservations, key=lambda r: (r["start_step"], r["ship_id"])):
            if res.get("status") == "berthed":
                if res["finish_step"] <= now:
                    res["finish_step"] = now + 1
                prev_finish = int(res["finish_step"])
                continue
            if prev_finish is not None and res["start_step"] < prev_finish:
                duration = int(res["finish_step"]) - int(res["start_step"])
                res["start_step"] = prev_finish
                res["finish_step"] = prev_finish + duration
            prev_finish = int(res["finish_step"])
            if abs(int(res["start_step"]) - int(res.get("informed_start", res["start_step"]))) >= gain:
                res["informed_start"] = int(res["start_step"])
                self.send(
                    receiver=str(res["ship_id"]),
                    performative=Performative.INFORM,
                    content={
                        "kind": "slot_update",
                        "berth_id": self.name,
                        "ship_id": res["ship_id"],
                        "start_step": int(res["start_step"]),
                        "finish_step": int(res["finish_step"]),
                    },
                    conversation_id=f"slot-{self.name}-{res['ship_id']}",
                )

    def _pull_forward_arrived_ship(self) -> None:
        """If idle, move the earliest reservation whose ship has already arrived up to now."""
        now = self.current_step + 1
        arrived = [
            r
            for r in self.reservations
            if r.get("status") == "reserved" and int(r.get("eta_step", 0)) <= now and int(r["start_step"]) > now
        ]
        if not arrived:
            return
        res = min(arrived, key=lambda r: (r["start_step"], r["ship_id"]))
        duration = int(res["finish_step"]) - int(res["start_step"])
        others = [r for r in self.reservations if r is not res]
        if all(not self._window_overlaps(now, now + duration, o["start_step"], o["finish_step"]) for o in others):
            old_start = res["start_step"]
            res["start_step"] = now
            res["finish_step"] = now + duration
            res["informed_start"] = now
            self.record_decision(
                decision_type="slot_pull_forward",
                options=[{"ship_id": res["ship_id"], "old_start": old_start, "new_start": now}],
                chosen=res["ship_id"],
                reason="berth idle and the ship is already at anchorage",
            )

    # ----- availability subscriptions -----
    def _handle_subscription(self, msg: Message) -> None:
        kind = msg.content.get("kind", "")
        ship_id = str(msg.content.get("ship_id", msg.sender))
        if kind == "availability_subscribe":
            self.beliefs["subscribers"][ship_id] = {
                "length_m": float(msg.content.get("length_m", 0.0)),
                "draft_m": float(msg.content.get("draft_m", 0.0)),
            }
        else:
            self.beliefs["subscribers"].pop(ship_id, None)

    def _handle_cancel(self, msg: Message) -> None:
        """A ship moved to another berth: free its reserved window here."""
        ship_id = str(msg.content["ship_id"])
        self.beliefs["reservations"] = [
            r for r in self.reservations if not (r["ship_id"] == ship_id and r.get("status") == "reserved")
        ]
        if self._notified_ready_ship == ship_id:
            self._notified_ready_ship = None

    def _announce_if_idle(self) -> None:
        """Tell subscribed ships that fit here that this berth is free now."""
        cfg = self.model.config
        if self.active_ship_id is not None or not cfg.rebid_enabled:
            self._idle_since = None
            return
        if self._idle_since is None:
            self._idle_since = self.current_step
        elif (self.current_step - self._idle_since) % cfg.berth_idle_announce_steps != 0:
            return
        upcoming = [int(r["start_step"]) for r in self.reservations]
        free_until = min(upcoming) if upcoming else None
        if free_until is not None and free_until - self.current_step <= cfg.rebid_min_gain_steps:
            return
        content: dict[str, Any] = {
            "kind": "berth_available",
            "berth_id": self.name,
            "length_m": self.length_m,
            "depth_m": self.depth_m,
            "free_from": self.current_step + 1,
            "free_until": free_until,
        }
        for ship_id, dims in sorted(self.beliefs["subscribers"].items()):
            if dims["length_m"] <= self.length_m and dims["draft_m"] <= self.depth_m:
                self.send(
                    receiver=ship_id,
                    performative=Performative.INFORM,
                    content=content,
                    conversation_id=f"avail-{self.name}-{self.current_step}",
                )
