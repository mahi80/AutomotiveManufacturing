"""Reading a task's records the way an agent does: through the environment's tools, a window of lots at a time."""
from __future__ import annotations

from assay_env.episode import Episode


def episode(task) -> Episode:
    """An investigation with room for every call needed to read all of a task's records."""
    return Episode(task, max_calls=100_000)


def ask(ep: Episode, tool: str, **args) -> list[dict]:
    """One tool call. Returns its rows."""
    out = ep.call(tool, args)
    if "error" in out:
        raise RuntimeError(f"{tool}{args}: {out['error']}")
    return out["rows"]


def ranges(ep: Episode) -> list[tuple[str, str]]:
    """The lot ranges an agent may ask for in one call, covering every lot of the task."""
    W, brief = ep.kit.W, ep.brief
    first, last, size = W.num(brief["lots"]["first"]), W.num(brief["lots"]["last"]), brief["limits"]["lots_per_call"]
    return [(W.name(n), W.name(min(n + size - 1, last))) for n in range(first, last + 1, size)]
