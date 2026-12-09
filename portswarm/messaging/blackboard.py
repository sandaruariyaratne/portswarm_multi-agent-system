"""Phase 2 Blackboard: shared indirect job board for cranes and trucks."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from portswarm.ontology.port_ontology import ContainerJob

if TYPE_CHECKING:
    from portswarm.environment.yard import Yard
    from portswarm.messaging.bus import MessageBus


class Blackboard:
    """Shared blackboard for indirect crane-to-truck coordination (non-agent).

    Cranes post container haulage jobs, idle trucks claim the nearest unclaimed
    job atomically, and all lifecycle events are logged on the MessageBus.
    """

    def __init__(self, bus: MessageBus, yard: Yard, stale_after_steps: int = 6) -> None:
        self.bus = bus
        self.yard = yard
        self.stale_after_steps = stale_after_steps
        self._jobs: dict[str, ContainerJob] = {}
        self._open_jobs: dict[str, ContainerJob] = {}
        self._unclaimed_jobs: dict[str, ContainerJob] = {}
        self._job_counter: int = 0
        self._container_counter: int = 0
        self._events_by_step: dict[int, list[dict[str, Any]]] = {}
        self.claim_delays: list[int] = []
        self._last_load_step: dict[str, int] = {}

    def post_job(
        self,
        crane_id: str,
        berth_id: str,
        ship_id: str,
        pickup_x: float,
        step: int,
        moves: int = 1,
    ) -> ContainerJob:
        self._job_counter += 1
        self._container_counter += 1
        job_id = f"job-{self._job_counter:04d}"
        container_id = f"MSCU{self._container_counter:06d}"
        block = self.yard.nearest_block(pickup_x)
        job = ContainerJob(
            job_id=job_id,
            crane_id=crane_id,
            berth_id=berth_id,
            ship_id=ship_id,
            container_id=container_id,
            pickup_x=pickup_x,
            drop_block=block.block_id,
            drop_x=block.x,
            posted_step=step,
            moves=max(1, int(moves)),
        )
        self._jobs[job_id] = job
        self._open_jobs[job_id] = job
        self._unclaimed_jobs[job_id] = job
        self._record_event("post", job_id, crane_id, None, step, f"posted {container_id} -> {block.block_id}")
        return job

    def claim_job(self, job_id: str, truck_id: str, step: int) -> bool:
        """Atomically claim an unclaimed job; first claim wins."""
        job = self._unclaimed_jobs.pop(job_id, None)
        if job is None or job.claimed_by is not None or job.completed_step is not None:
            return False
        job.claimed_by = truck_id
        job.claimed_step = step
        job.stale = False
        self.claim_delays.append(max(0, step - job.posted_step))
        self._record_event("claim", job_id, job.crane_id, truck_id, step, f"claimed by {truck_id}")
        return True

    def try_load(self, job_id: str, step: int) -> bool:
        """Hand the container to the truck under the crane.

        A crane's spreader loads at most one truck per step, so this is the
        physical limit on a crane's rate. Returns False if the crane is busy.
        """
        job = self._jobs.get(job_id)
        if job is None or job.cancelled or job.picked_up_step is not None:
            return False
        if self._last_load_step.get(job.crane_id) == step:
            return False
        self._last_load_step[job.crane_id] = step
        job.picked_up_step = step
        return True

    def cancel_job(self, job_id: str) -> None:
        """Withdraw a job whose container was never loaded (crane released or failed)."""
        job = self._jobs.get(job_id)
        if job is None or job.picked_up_step is not None or job.completed_step is not None:
            return
        job.cancelled = True
        self._open_jobs.pop(job_id, None)
        self._unclaimed_jobs.pop(job_id, None)

    def complete_job(self, job_id: str, truck_id: str, step: int) -> None:
        job = self._open_jobs.pop(job_id, None)
        if job is None or job.completed_step is not None:
            return
        self._unclaimed_jobs.pop(job_id, None)
        job.completed_step = step
        self.yard.deliver(job.drop_block, count=1)
        self._record_event("complete", job_id, job.crane_id, truck_id, step, f"delivered to {job.drop_block}")

    def tick(self, step: int) -> None:
        """Flag open unclaimed jobs older than `stale_after_steps` as stale."""
        for job in self._unclaimed_jobs.values():
            if not job.stale and (step - job.posted_step) >= self.stale_after_steps:
                job.stale = True
                self._record_event("stale", job.job_id, job.crane_id, None, step, f"{job.job_id} stale")

    def get_job(self, job_id: str) -> ContainerJob | None:
        return self._jobs.get(job_id)

    def open_jobs(self) -> list[ContainerJob]:
        return list(self._open_jobs.values())

    def open_unclaimed_jobs(self) -> list[ContainerJob]:
        return list(self._unclaimed_jobs.values())

    def events_at_step(self, step: int) -> list[dict[str, Any]]:
        return self._events_by_step.get(step, [])

    def _record_event(
        self,
        event_type: str,
        job_id: str,
        crane_id: str,
        truck_id: str | None,
        step: int,
        summary: str,
    ) -> None:
        ev = {
            "type": event_type,
            "job_id": job_id,
            "crane_id": crane_id,
            "truck_id": truck_id,
            "step": step,
        }
        self._events_by_step.setdefault(step, []).append(ev)
        sender = truck_id if truck_id is not None else crane_id
        receiver = crane_id if truck_id is not None else "blackboard"
        self.bus.log_blackboard_event(
            step=step,
            event_type=event_type,
            sender=sender,
            receiver=receiver,
            job_id=job_id,
            summary=summary,
            content=ev,
        )


class CraneJobQueue:
    """Per-crane bookkeeping for blackboard jobs (shared by MAS cranes and the FCFS baseline).

    The crane posts one job per step while fewer than ``max_open`` of its jobs
    are still waiting for a truck. Moves count as done when a truck has loaded
    the container, so more trucks let a crane work closer to its full rate.
    """

    def __init__(self) -> None:
        self.open_job_ids: list[str] = []
        self.move_acc: float = 0.0

    def reset(self, bb: Blackboard | None) -> None:
        if bb is not None:
            for job_id in self.open_job_ids:
                bb.cancel_job(job_id)
        self.open_job_ids = []
        self.move_acc = 0.0

    def step(
        self,
        bb: Blackboard,
        crane_id: str,
        berth_id: str,
        ship_id: str,
        pickup_x: float,
        step: int,
        rate_per_step: float,
        max_open: int,
    ) -> int:
        """Collect moves handed over to trucks and post a new job if allowed. Returns moves done."""
        handed = 0
        still_open: list[str] = []
        for job_id in self.open_job_ids:
            job = bb.get_job(job_id)
            if job is None or job.cancelled:
                continue
            if job.picked_up_step is not None:
                handed += job.moves
            else:
                still_open.append(job_id)
        self.open_job_ids = still_open

        if len(self.open_job_ids) < max_open:
            self.move_acc += rate_per_step
            moves = int(self.move_acc)
            if moves > 0:
                self.move_acc -= moves
                job = bb.post_job(
                    crane_id=crane_id,
                    berth_id=berth_id,
                    ship_id=ship_id,
                    pickup_x=pickup_x,
                    step=step,
                    moves=moves,
                )
                self.open_job_ids.append(job.job_id)
        return handed
