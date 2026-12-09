"""Phase 2 Yard environment (blocks behind the quay road, not an agent)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class YardBlock:
    block_id: str
    x: float
    capacity: int
    containers: int = 0

    @property
    def fill_ratio(self) -> float:
        return min(1.0, self.containers / max(1, self.capacity))


class Yard:
    """Container storage yard behind the quay road."""

    def __init__(self, num_blocks: int = 6, capacity_per_block: int = 5000) -> None:
        self.blocks: list[YardBlock] = []
        for idx in range(num_blocks):
            x = (idx + 0.5) / max(1, num_blocks)
            self.blocks.append(
                YardBlock(
                    block_id=f"Y{idx + 1}",
                    x=round(x, 4),
                    capacity=capacity_per_block,
                )
            )
        self._by_id = {b.block_id: b for b in self.blocks}

    def nearest_block(self, x: float) -> YardBlock:
        return min(self.blocks, key=lambda b: abs(b.x - x))

    def deliver(self, block_id: str, count: int = 1) -> None:
        blk = self._by_id.get(block_id)
        if blk is not None:
            blk.containers = min(blk.capacity, blk.containers + count)
