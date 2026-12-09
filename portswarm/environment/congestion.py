"""Phase 2 road congestion travel-time model."""

from __future__ import annotations


def compute_congestion_multiplier(
    active_trucks: int,
    road_capacity: float,
    alpha: float,
    beta: float,
) -> float:
    """Return multiplier >= 1.0: 1 + alpha * (active_trucks / road_capacity) ** beta."""
    ratio = max(0.0, float(active_trucks) / max(1.0, float(road_capacity)))
    return 1.0 + alpha * (ratio ** beta)


def compute_travel_minutes(
    free_flow_minutes: float,
    active_trucks: int,
    road_capacity: float,
    alpha: float,
    beta: float,
) -> float:
    """Compute congested one-way travel time in minutes."""
    return free_flow_minutes * compute_congestion_multiplier(
        active_trucks=active_trucks,
        road_capacity=road_capacity,
        alpha=alpha,
        beta=beta,
    )


def compute_speed_factor(
    active_trucks: int,
    road_capacity: float,
    alpha: float,
    beta: float,
) -> float:
    """Return normalized speed factor in (0, 1] relative to free flow."""
    return 1.0 / compute_congestion_multiplier(
        active_trucks=active_trucks,
        road_capacity=road_capacity,
        alpha=alpha,
        beta=beta,
    )


class RoadSensor:
    """The quay road as part of the environment, not an agent.

    Each truck reports only its own position on the road (driving or not). At the
    start of every step the road freezes how many trucks are on it, and trucks
    perceive that aggregate density, like a traffic loop detector. A truck never
    reads another truck's state, and the count does not depend on activation order.
    """

    def __init__(self) -> None:
        self._on_road: set[str] = set()
        self.active_trucks: int = 0

    def report(self, truck_id: str, driving: bool) -> None:
        if driving:
            self._on_road.add(truck_id)
        else:
            self._on_road.discard(truck_id)

    def tick(self) -> None:
        """Freeze the occupancy measured during the previous step."""
        self.active_trucks = len(self._on_road)
