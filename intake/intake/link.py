"""Linking records into cases: the complaint, the report raised for it, the 8D, and the routine records of the same lots.

A case grows from records of a problem: a nonconformance report, a supplier corrective action request, a warranty return,
an 8D. Two of them belong together when they share a number: a document number, a lot, a supplier's lot. What a number
looks like at a plant is written in the plant's profile.

Routine records (an incoming inspection, a line of a reject register) are attached to every case that names their lot.
They never join two cases to each other: a coil goes into many lots, and that alone does not make one problem. For the
same reason a supplier's lot or heat number only attaches records; it does not make one case out of two problems.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Iterator

from .extract import Profile

PROBLEMS = ("eight_d", "nonconformance", "warranty_return", "supplier_car")
ATTACH_ONLY = {"supplier_lot"}
# Fields whose value is itself a number of one kind, with the field that names the record on a screen first.
OWN = {
    "incoming_inspection": {"report_no": "document", "supplier_lot": "supplier_lot", "our_lot": "lot"},
    "supplier_car": {"request_no": "document", "supplier_lot": "supplier_lot"},
    "nonconformance": {"report_no": "document", "lot": "lot", "corrective_action_ref": "document"},
    "defect_log": {"lot": "lot"},
    "warranty_return": {"claim_no": "claim", "lot": "lot", "eight_d_no": "document"},
    "eight_d": {"number": "document"},
}
TITLE = {"eight_d": "problem", "nonconformance": "defect", "warranty_return": "fault_reported", "supplier_car": "problem"}
_RANGE = r"\s*(?:to|till|until|through|[-–—])\s*"


def label(record: dict) -> str:
    """A short name for a record on a screen: its own number, or its lot."""
    data, kind = record["data"], record["record_type"]
    if kind == "defect_log":
        return f"lot {data.get('lot') or '?'}"
    return next((str(data[f]) for f in OWN[kind] if data.get(f)), record["source"]["place"])


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def _expand(first: str, last: str) -> set[str]:
    """'L-0409' and 'L-0416' -> the eight lot numbers from one to the other."""
    a, b = re.fullmatch(r"(.*?)(\d+)", first), re.fullmatch(r"(.*?)(\d+)", last)
    if not a or not b or a.group(1) != b.group(1) or len(a.group(2)) != len(b.group(2)):
        return set()
    low, high = int(a.group(2)), int(b.group(2))
    return {f"{a.group(1)}{n:0{len(a.group(2))}d}" for n in range(low, high + 1)} if 0 < high - low <= 200 else set()


def found_in(text: str, patterns: list[re.Pattern]) -> set[str]:
    out = set()
    for p in patterns:
        if p.groups == 0 and not p.pattern.startswith("(?"):
            for m in re.finditer(f"({p.pattern}){_RANGE}({p.pattern})", text, p.flags):
                out |= _expand(m.group(1), m.group(2))
        out |= {m.group(1) if p.groups else m.group(0) for m in p.finditer(text)}
    return {t.upper() for t in out}


def tokens(record: dict, profile: Profile, own_only: bool = False) -> set[tuple[str, str]]:
    """Every number in the record that can tie it to another: (kind, number)."""
    out, data = set(), record["data"]
    for name, kind in OWN[record["record_type"]].items():
        value = data.get(name)
        if not isinstance(value, str) or not value.strip():
            continue
        found = found_in(value, profile.references.get(kind, []))
        if not found and len(value) <= 40 and any(ch.isdigit() for ch in value):
            found = {" ".join(value.upper().split())}                 # the field holds the number and nothing else
        out |= {(kind, t) for t in found}
    if not own_only:
        text = "\n".join(_strings(data)) + "\n" + "\n".join(str(e["value"]) for e in record.get("extras", []))
        for kind, patterns in profile.references.items():
            out |= {(kind, t) for t in found_in(text, patterns)}
    return out


def build_cases(records: list[dict], profile: Profile, plant: str) -> list[dict]:
    """All cases of one plant, rebuilt from its records."""
    problems = [r for r in records if r["record_type"] in PROBLEMS]
    routine = [r for r in records if r["record_type"] not in PROBLEMS]
    seen = {r["record_id"]: tokens(r, profile) for r in problems}
    parent = {r["record_id"]: r["record_id"] for r in problems}

    def root(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    holders: dict[tuple[str, str], str] = {}
    for r in problems:
        for token in seen[r["record_id"]]:
            if token[0] in ATTACH_ONLY:
                continue
            if token in holders:
                parent[root(r["record_id"])] = root(holders[token])
            else:
                holders[token] = r["record_id"]
    groups: dict[str, list[dict]] = {}
    for r in problems:
        groups.setdefault(root(r["record_id"]), []).append(r)

    cases = []
    for members in groups.values():
        named = set().union(*(seen[r["record_id"]] for r in members))
        attached = [(r, tokens(r, profile, own_only=True) & named) for r in routine]
        attached = [(r, shared) for r, shared in attached if shared]
        members.sort(key=lambda r: (PROBLEMS.index(r["record_type"]), label(r)))
        lead = members[0]
        entries = []
        for r in members:
            others = set().union(*(seen[o["record_id"]] for o in members if o is not r)) if len(members) > 1 else set()
            entries.append(_entry(r, "problem", {t for t in seen[r["record_id"]] & others if t[0] not in ATTACH_ONLY}))
        entries += [_entry(r, "evidence", shared) for r, shared in sorted(attached, key=lambda x: (x[0]["record_type"], label(x[0])))]
        days = sorted(d for e in entries for d in e.pop("dates"))
        cases.append({
            "_id": hashlib.sha1((plant + "|" + "|".join(sorted(r["record_id"] for r in members))).encode()).hexdigest()[:12],
            "plant": plant, "title": str(lead["data"].get(TITLE[lead["record_type"]]) or label(lead))[:160],
            "records": entries, "families": sorted({e["family"] for e in entries}),
            "numbers": sorted(f"{kind.replace('_', ' ')} {value}" for kind, value in named)[:60],
            "first_date": days[0] if days else None, "last_date": days[-1] if days else None,
        })
    return sorted(cases, key=lambda c: (-len(c["records"]), c["title"]))


def _entry(record: dict, role: str, shared: set[tuple[str, str]]) -> dict:
    data = record["data"]
    dates = [v for k, v in data.items() if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)]
    return {"record_id": record["record_id"], "record_type": record["record_type"], "family": record["family"], "label": label(record),
            "role": role, "by": sorted(f"{kind.replace('_', ' ')} {value}" for kind, value in shared)[:60], "dates": dates}
