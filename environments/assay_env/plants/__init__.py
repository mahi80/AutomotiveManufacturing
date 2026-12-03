"""The plants an agent can investigate.

Each plant is two modules. The world module (fasteners.py, tablets.py) runs the plant and
hides a fault in it. The kit module (fasteners_kit.py, tablets_kit.py) is the plant as an
agent sees it: the tools, the brief, and a reference solver that uses only those tools.
"""
from __future__ import annotations

from importlib import import_module

NAMES = ["fasteners", "tablets"]


def get(name: str):
    """The kit for one plant."""
    if name not in NAMES:
        raise ValueError(f"Unknown plant {name!r}. Choose one of: {', '.join(NAMES)}")
    return import_module(f"{__name__}.{name}_kit")
