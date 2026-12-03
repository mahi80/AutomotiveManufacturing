"""One module a plant: its description, and how to read one set of its records."""
from importlib import import_module

NAMES = ["fasteners", "moulding", "tablets"]


def get(name: str):
    if name not in NAMES:
        raise ValueError(f"Unknown plant {name!r}. The plants are: {', '.join(NAMES)}.")
    return import_module(f"{__name__}.{name}")
