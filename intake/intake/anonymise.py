"""Coding a record before it may leave the plant, from a code book that stays at the plant.

The code book is a YAML file the plant keeps: a secret, the names to code (customers, suppliers, people, the plant itself,
part numbers) and patterns for numbers that carry a year or an identity (document numbers, lot numbers).

    names and words     -> a code such as CUST-3fa9c1. The same name always gets the same code; the code comes from the
                           name and the secret, so no table of codes has to be stored or sent.
    numbers in a row    -> lot numbers keep their order: every number moves by the same secret amount, so a range such as
                           "0409 to 0416" is still a range of eight lots.
    dates               -> every date moves by the same secret number of days, a multiple of seven. Intervals and
                           weekdays stay true; the real dates do not leave.
    e-mail, phone, web address, tax and vehicle numbers -> removed.

Then the text that was not replaced is scanned for what may still give something away: a day and month without a year,
a year on its own or inside a number, a week number, a title before a name, a long number. Anything found blocks release.

What this does not do: find a name that is not in the code book. Names are not recognised by their shape here.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import re
from pathlib import Path
from typing import Any, Optional

import yaml

from . import dates
from .extract import field_kinds
from .records import TYPES

BUILT_IN = [
    ("[email]", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("[web address]", re.compile(r"(?:https?://|www\.)[^\s,;)]+", re.I)),
    ("[tax number]", re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]\b|\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("[vehicle id]", re.compile(r"\b(?=[A-HJ-NPR-Z\d]*\d)(?=[A-HJ-NPR-Z\d]*[A-HJ-NPR-Z])[A-HJ-NPR-Z\d]{17}\b")),
    ("[vehicle number]", re.compile(r"\b[A-Z]{2}[ -]?\d{1,2}[ -]?[A-Z]{1,3}[ -]?\d{4}\b")),
    ("[phone]", re.compile(r"(?<![\w-])(?:\+\d{1,3}[ -]?\d[\d -]{7,12}\d|(?:\+91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}|0\d{2,4}[ -]\d{6,8})(?![\w-])")),
]
LEFT_BEHIND = [
    ("a title before a name", re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Shri|Smt|Sri|Er)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?")),
    ("a long number", re.compile(r"(?<!\d)\d{9,}(?!\d)")),
]


class CodeBook:
    def __init__(self, raw: dict, source: str = "code book"):
        for key in ("plant", "secret"):
            if not raw.get(key):
                raise ValueError(f"{source}: '{key}' is missing")
        if len(str(raw["secret"])) < 16:
            raise ValueError(f"{source}: the secret must be at least 16 characters")
        self.plant, self._secret = str(raw["plant"]), str(raw["secret"]).encode()
        self.day_first = str(raw.get("dates", "day first")).lower().startswith("day")
        self.days = int(raw["day_offset"]) if raw.get("day_offset") is not None else -7 * (8 + self._number("days") % 45)
        self._terms: list[tuple[re.Pattern, str]] = []
        for prefix, words in (raw.get("terms") or {}).items():
            for word in words:
                pattern = re.compile(r"(?<!\w)" + r"\s+".join(map(re.escape, str(word).split())) + r"(?!\w)", re.I)
                self._terms.append((pattern, f"{prefix}-{self._digest(prefix, ' '.join(str(word).lower().split()))}"))
        self._terms.sort(key=lambda t: -len(t[0].pattern))            # the longer name first: "Customer AB" before "Customer A"
        self._patterns = []
        for p in raw.get("patterns") or []:
            if p.get("as") not in ("code", "sequence"):
                raise ValueError(f"{source}: pattern '{p.get('name')}' needs as: code or as: sequence")
            self._patterns.append((re.compile(p["regex"]), p["as"], p["prefix"], 1000 + self._number("sequence|" + p["name"]) % 8000))
        self._allow = [re.compile(a, re.I) for a in raw.get("allow") or []]

    @classmethod
    def load(cls, path: Path) -> "CodeBook":
        return cls(yaml.safe_load(Path(path).read_text(encoding="utf-8")), str(path))

    def _digest(self, *parts: str) -> str:
        return hmac.new(self._secret, "|".join(parts).encode(), hashlib.sha256).hexdigest()[:6]

    def _number(self, what: str) -> int:
        return int(hmac.new(self._secret, what.encode(), hashlib.sha256).hexdigest()[:8], 16)

    def code_id(self, record_id: str) -> str:
        """The id a record carries outside. The id used at the plant is built from the record's own number, so it stays."""
        return hmac.new(self._secret, ("id|" + record_id).encode(), hashlib.sha256).hexdigest()[:16]

    def date(self, iso: str) -> str:
        return (dt.date.fromisoformat(iso) + dt.timedelta(days=self.days)).isoformat()

    def text(self, text: str) -> tuple[str, dict, list[dict]]:
        """Code one piece of text. Returns the new text, how many replacements of each kind, and what may be left behind."""
        spans: list[tuple[int, int, str, str]] = []                  # start, end, replacement, kind

        def take(start: int, end: int, new: str, kind: str):
            if not any(start < e and s < end for s, e, _, _ in spans):
                spans.append((start, end, new, kind))

        for pattern, code in self._terms:
            for m in pattern.finditer(text):
                take(m.start(), m.end(), code, "names")
        for pattern, how, prefix, offset in self._patterns:
            for m in pattern.finditer(text):
                lead = m.expand(prefix)
                if how == "code":
                    take(m.start(), m.end(), f"{lead}-{self._digest(lead, m.group(0).upper())}", "numbers")
                else:
                    digits = m.group(m.lastindex or 0)
                    take(m.start(), m.end(), f"{lead}-{int(digits) + offset:0{len(digits)}d}", "numbers")
        for label, pattern in BUILT_IN:
            for m in pattern.finditer(text):
                take(m.start(), m.end(), label, "contact details")
        for found in dates.find_dates(text, self.day_first):
            take(found.start, found.end, dates.render(found.date + dt.timedelta(days=self.days), found.style), "dates")
        spans.sort()
        out, last, counts, left = [], 0, {}, []
        for start, end, new, kind in spans + [(len(text), len(text), "", "")]:
            gap = text[last:start]
            for kind_left, piece in dates.leftovers(gap, self.day_first) + [(k, m.group(0)) for k, p in LEFT_BEHIND for m in p.finditer(gap)]:
                if not any(a.search(piece) for a in self._allow):
                    left.append({"kind": kind_left, "text": piece})
            out += [gap, new]
            last = end
            if kind:
                counts[kind] = counts.get(kind, 0) + 1
        return "".join(out), counts, left

    def record(self, record: dict) -> dict:
        """The coded copy of a record: what may leave once a person approves it."""
        kind = TYPES[record["record_type"]]
        totals: dict[str, int] = {}
        left: list[dict] = []

        def walk(value: Any, path: str, kinds: Optional[dict]) -> Any:
            if isinstance(value, dict):
                return {k: walk(v, f"{path}.{k}" if path else k, kinds) for k, v in value.items()}
            if isinstance(value, list):
                rows = field_kinds(kind.row_model) if kind.row_model and path == kind.rows else None
                return [walk(v, f"{path}[{n}]", rows) for n, v in enumerate(value)]
            if not isinstance(value, str):
                return value
            name = path.rsplit(".", 1)[-1]
            if kinds and kinds.get(name) == "date":
                totals["dates"] = totals.get("dates", 0) + 1
                return self.date(value)
            new, counts, found = self.text(value)
            for k, n in counts.items():
                totals[k] = totals.get(k, 0) + n
            left.extend({"path": path, **f} for f in found)
            return new

        data = walk(record["data"], "", field_kinds(kind.model))
        extras = []
        for n, e in enumerate(record.get("extras", [])):               # a label can hold a name too: the title of a sheet, say
            extras.append({"label": walk(e["label"], f"extras[{n}] label", None), "value": walk(e["value"], f"extras[{n}] {e['label']}", None)})
        return {
            "_id": self.code_id(record["record_id"]), "record_id": record["record_id"], "plant": self.plant,
            "record_type": record["record_type"], "family": record["family"], "kit_format": record["kit_format"],
            "data": data, "extras": extras,
            "checks": [{"name": c["name"], "ok": c["ok"], "level": c["level"]} for c in record.get("checks", [])],
            "replaced": totals, "left_behind": left,
        }
