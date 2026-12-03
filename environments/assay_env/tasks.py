"""The task list. A task is one run of a plant with one hidden fault.

Tasks come in blocks, one task for each of the plant's faults, in an order that changes from
block to block. Blocks alternate between level 1 and level 2, and every fifth block is held
out for evaluation, so nothing a model trains on is used to test it.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from . import plants

BLOCKS = 30
FIRST_SEED = {"fasteners": 1000, "tablets": 5000}


@dataclass(frozen=True)
class Task:
    id: str
    plant: str
    seed: int
    level: int
    split: str
    fault: str                       # hidden: never written to a task list or shown to an agent

    def public(self) -> dict:
        return {"id": self.id, "plant": self.plant, "seed": self.seed, "level": self.level, "split": self.split}


def count(plant: str = "fasteners") -> int:
    """How many tasks the default set holds for a plant: 30 blocks."""
    return BLOCKS * len(plants.get(plant).W.FAULTS)


def task(i: int, plant: str = "fasteners") -> Task:
    if i < 0:
        raise ValueError("Task numbers start at 0")
    faults = plants.get(plant).W.FAULTS
    block, slot = divmod(i, len(faults))
    key = f"assay/tasks/{block}" if plant == "fasteners" else f"assay/tasks/{plant}/{block}"
    order = random.Random(key).sample(faults, len(faults))
    return Task(id=f"{plant}-{i:04d}", plant=plant, seed=FIRST_SEED[plant] + i, level=1 + block % 2,
                split="held_out" if block % 5 == 4 else "train", fault=order[slot])


def tasks(n: int | None = None, split: str | None = None, plant: str = "fasteners") -> list[Task]:
    return [t for t in (task(i, plant) for i in range(count(plant) if n is None else n)) if split in (None, t.split)]


def pick(spec: str, plant: str = "fasteners") -> list[Task]:
    """'0-20', '3,8,15' or 'all'."""
    if spec == "all":
        return tasks(plant=plant)
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += [task(i, plant) for i in range(int(a), int(b or a) + 1)]
    return out
