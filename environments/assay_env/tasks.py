"""The task list. A task is one run of a plant with one hidden fault.

Tasks come in blocks, one task for each fault, in an order that changes from block to block.
Blocks alternate between level 1 and level 2, and every fifth block is held out for
evaluation, so nothing a model trains on is used to test it.

A task number never changes what it stands for. The set as first built comes first: 30 blocks
of the faults a plant had then. Faults added since (a plant's ADDED) have 30 blocks of their
own after it. So a result on an old task still means what it meant, and the default set has
every fault 30 times.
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

    @property
    def number(self) -> int:
        """Its place in the plant's task list: the number task() takes."""
        return int(self.id.rpartition("-")[2])


def count(plant: str = "fasteners") -> int:
    """How many tasks the default set holds for a plant: every fault 30 times."""
    return BLOCKS * len(plants.get(plant).W.FAULTS)


def parts(plant: str) -> list[tuple[int, list, str]]:
    """The default set in the order it grew: (first task number, the faults in each block, what names the part)."""
    W = plants.get(plant).W
    first = [f for f in W.FAULTS if f not in W.ADDED]
    return [(0, first, "assay/tasks" if plant == "fasteners" else f"assay/tasks/{plant}"), (BLOCKS * len(first), W.ADDED, f"assay/tasks/{plant}/added")]


def task(i: int, plant: str = "fasteners") -> Task:
    if i < 0:
        raise ValueError("Task numbers start at 0")
    if i < count(plant):
        start, faults, named = max(part for part in parts(plant) if part[0] <= i)
    else:                                       # beyond the default set: more blocks, of every fault
        start, faults, named = count(plant), plants.get(plant).W.FAULTS, f"assay/tasks/{plant}/more"
    block, slot = divmod(i - start, len(faults))
    order = random.Random(f"{named}/{block}").sample(faults, len(faults))
    return Task(id=f"{plant}-{i:04d}", plant=plant, seed=FIRST_SEED[plant] + i, level=1 + block % 2,
                split="held_out" if block % 5 == 4 else "train", fault=order[slot])


def one_of_each(plant: str = "fasteners") -> list[Task]:
    """One task for each fault, all at level 1: the first block of each part of the default set."""
    return [task(start + slot, plant) for start, faults, _ in parts(plant) for slot in range(len(faults))]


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
