"""The task list. A task is one run of the plant with one hidden fault.

Tasks come in blocks of seven, one for each fault, in an order that changes from block to
block. Blocks alternate between level 1 and level 2, and every fifth block is held out for
evaluation, so nothing a model trains on is used to test it.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from . import plant

COUNT = 210
FIRST_SEED = 1000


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


def task(i: int) -> Task:
    if i < 0:
        raise ValueError("Task numbers start at 0")
    block, slot = divmod(i, len(plant.FAULTS))
    order = random.Random(f"assay/tasks/{block}").sample(plant.FAULTS, len(plant.FAULTS))
    return Task(id=f"fasteners-{i:04d}", plant=plant.PLANT, seed=FIRST_SEED + i, level=1 + block % 2,
                split="held_out" if block % 5 == 4 else "train", fault=order[slot])


def tasks(count: int = COUNT, split: str | None = None) -> list[Task]:
    return [t for t in map(task, range(count)) if split in (None, t.split)]


def pick(spec: str) -> list[Task]:
    """'0-20', '3,8,15' or 'all'."""
    if spec == "all":
        return tasks()
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += [task(i) for i in range(int(a), int(b or a) + 1)]
    return out
