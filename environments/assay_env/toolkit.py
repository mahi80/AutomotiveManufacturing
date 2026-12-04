"""What every plant's tools share: the tool definition, the argument check and the range of lots."""
from __future__ import annotations

MAX_LOTS = 40                            # a query returns at most this many lots or batches


class ToolError(Exception):
    """A call the plant cannot answer. The message goes back to the agent."""


def tool(name, description, properties=None, required=()):
    return {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties or {}, "required": list(required), "additionalProperties": False}}


TEXT_LIST = {"type": "array", "items": {"type": "string"}}


def span(lots: list[dict], first, last, num, unit=("lot", "lots")):
    """The lots numbered first to last, in either order: (chosen, note). At most MAX_LOTS are returned."""
    a, b = sorted((num(first), num(last)))
    if a < 0:
        raise ToolError(f"Give {unit[0]} numbers such as {lots[0]['lot']}.")
    chosen = [l for l in lots if a <= num(l["lot"]) <= b]
    if not chosen:
        raise ToolError(f"No {unit[1]} in that range. {unit[1].capitalize()} run from {lots[0]['lot']} to {lots[-1]['lot']}.")
    if len(chosen) > MAX_LOTS:
        return chosen[:MAX_LOTS], f"Only the first {MAX_LOTS} {unit[1]} are shown. Ask again from {chosen[MAX_LOTS]['lot']} for the rest."
    return chosen, None


def answer(rows, note=None):
    return {"rows": rows, "note": note} if note else {"rows": rows}


def around(brief: dict, world) -> dict:
    """The 40 lots around the lot the brief is about."""
    n, lo, hi = (world.num(x) for x in (brief["complaint"]["lot"], brief["lots"]["first"], brief["lots"]["last"]))
    return {"first": world.name(max(lo, n - 20)), "last": world.name(min(hi, n + 19))}


def check(tools: dict, name: str, args: dict) -> None:
    """Refuse a call whose arguments do not fit the tool. tools: {name: definition}."""
    if name not in tools:
        raise ToolError(f"Unknown tool {name!r}. The tools are: {', '.join(tools)}.")
    spec = tools[name]["parameters"]
    extra, missing = sorted(set(args) - set(spec["properties"])), [k for k in spec["required"] if k not in args]
    if extra or missing:
        raise ToolError(f"{name} takes: {', '.join(spec['properties']) or 'nothing'}." + (f" Missing: {', '.join(missing)}." if missing else "")
                        + (f" Not known: {', '.join(extra)}." if extra else ""))
    for key, value in args.items():
        want = spec["properties"][key]["type"]
        if ((want == "string" and not isinstance(value, str)) or (want == "array" and not (isinstance(value, list) and all(isinstance(v, str) for v in value)))
                or (want == "integer" and (isinstance(value, bool) or not isinstance(value, int)))):
            raise ToolError(f"{key} must be {'text' if want == 'string' else 'a whole number' if want == 'integer' else 'a list of text values'}.")
