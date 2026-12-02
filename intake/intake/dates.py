"""Finding dates in text, and writing a date back in the style it was found in.

Two users: the extractor, which turns "7 Jan 2026, shift B" into a date, and the anonymiser, which moves every
date by the plant's secret number of days and writes it back the way the plant wrote it.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
_MON = "|".join(f"{m[:3]}(?:{m[3:]})?" if len(m) > 3 else m for m in MONTHS) + "|sept"
_YEAR = r"(?P<y>(?:19|20)\d\d|\d\d)"
# A date written in numbers must not be the middle of a longer number, but it may end a sentence: "... on 06.01.2026."
_BEFORE, _AFTER = r"(?<!\d)(?<!\d[-/.])", r"(?!\d|[-/.]\d)"

_PATTERNS = [
    ("iso", re.compile(rf"{_BEFORE}(?P<y>(?:19|20)\d\d)(?P<sep>[-/.])(?P<m>\d{{1,2}})(?P=sep)(?P<d>\d{{1,2}}){_AFTER}")),
    ("num", re.compile(rf"{_BEFORE}(?P<a>\d{{1,2}})(?P<sep>[-/.])(?P<b>\d{{1,2}})(?P=sep){_YEAR}{_AFTER}")),
    ("dmy", re.compile(rf"(?<!\w)(?P<d>\d{{1,2}})(?:st|nd|rd|th)?(?P<sep>[ -]|\s*)(?P<mon>{_MON})\.?(?P<sep2>,?\s*|-|\s*'){_YEAR}(?!\d)", re.I)),
    ("mdy", re.compile(rf"(?<!\w)(?P<mon>{_MON})\.?\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?,?\s+(?P<y>(?:19|20)\d\d)(?!\d)", re.I)),
]


@dataclass
class Found:
    start: int
    end: int
    date: dt.date
    style: dict


def _year(text: str) -> int:
    y = int(text)
    return y if len(text) == 4 else (2000 + y if y < 70 else 1900 + y)


def _month(text: str) -> int:
    return next(i for i, m in enumerate(MONTHS, 1) if m.startswith(text.lower()[:3]))


def find_dates(text: str, day_first: bool = True) -> list[Found]:
    """Every date in the text, left to right. Two-part numeric dates are read day first unless told otherwise."""
    found: list[Found] = []
    for name, pattern in _PATTERNS:
        for m in pattern.finditer(text):
            if any(m.start() < f.end and f.start < m.end() for f in found):
                continue
            g = m.groupdict()
            try:
                if name == "iso":
                    date = dt.date(int(g["y"]), int(g["m"]), int(g["d"]))
                    style = {"kind": "iso", "sep": g["sep"], "pad": len(g["m"]) == 2}
                elif name == "num":
                    a, b = int(g["a"]), int(g["b"])
                    day, month = (a, b) if (day_first and b <= 12) or a > 12 else (b, a)
                    date = dt.date(_year(g["y"]), month, day)
                    style = {"kind": "num", "sep": g["sep"], "pad": len(g["a"]) == 2, "y4": len(g["y"]) == 4, "day_first": day == a,
                             "unsure": a <= 12 and b <= 12 and a != b}
                else:
                    date = dt.date(_year(g["y"]), _month(g["mon"]), int(g["d"]))
                    word = g["mon"]
                    style = {"kind": name, "long": len(word) > 3 and word.lower() != "sept", "case": "upper" if word.isupper() else "title" if word[0].isupper() else "lower",
                             "sep": g.get("sep", " "), "sep2": g.get("sep2", " "), "y4": len(g["y"]) == 4, "pad": len(g["d"]) == 2}
            except ValueError:
                continue                      # 31.02.2026 and the like: not a date
            found.append(Found(m.start(), m.end(), date, style))
    return sorted(found, key=lambda f: f.start)


def render(date: dt.date, style: dict) -> str:
    """Write a date the way the original was written."""
    day = f"{date.day:02d}" if style.get("pad") else str(date.day)
    year = str(date.year) if style.get("y4", True) else f"{date.year % 100:02d}"
    if style["kind"] == "iso":
        return f"{date.year}{style['sep']}{date.month:02d}{style['sep']}{date.day:02d}" if style["pad"] else f"{date.year}{style['sep']}{date.month}{style['sep']}{date.day}"
    if style["kind"] == "num":
        month = f"{date.month:02d}" if style.get("pad") else str(date.month)
        first, second = (day, month) if style["day_first"] else (month, day)
        return f"{first}{style['sep']}{second}{style['sep']}{year}"
    word = MONTHS[date.month - 1] if style["long"] else MONTHS[date.month - 1][:3]
    word = {"upper": word.upper(), "title": word.title(), "lower": word}[style["case"]]
    if style["kind"] == "mdy":
        return f"{word} {day}, {year}"
    return f"{day}{style['sep']}{word}{style['sep2']}{year}"


def shift_text(text: str, days: int, day_first: bool = True) -> tuple[str, int]:
    """Move every date in the text by a number of days. Returns the new text and how many dates were moved."""
    out, last, hits = [], 0, find_dates(text, day_first)
    for f in hits:
        out += [text[last:f.start], render(f.date + dt.timedelta(days=days), f.style)]
        last = f.end
    return "".join(out) + text[last:], len(hits)


# What may be left of a date after the dates above are moved: a day and month without a year, a year on its own
# or inside a document number, a week number.
_LEFTOVER = [
    ("day and month without a year", re.compile(rf"(?<!\w)\d{{1,2}}(?:st|nd|rd|th)?[ -]?(?:{_MON})\b", re.I)),
    ("month and day without a year", re.compile(rf"(?<!\w)(?:{_MON})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\b", re.I)),
    ("text that looks like a date", re.compile(rf"{_BEFORE}\d{{1,4}}([-/.])\d{{1,2}}\1\d{{2,4}}{_AFTER}")),
    ("year", re.compile(r"(?<![\d.,])(?:199\d|20[0-3]\d)(?!\d|[.,]\d)")),
    ("week number", re.compile(r"\b(?:week|wk|cw|kw)\.?\s*\d{1,2}\b", re.I)),
]


def leftovers(text: str, day_first: bool = True) -> list[tuple[str, str]]:
    """Pieces of the text that could still give a date away. Full dates are not listed: those can be moved."""
    taken = [(f.start, f.end) for f in find_dates(text, day_first)]
    out = []
    for kind, pattern in _LEFTOVER:
        for m in pattern.finditer(text):
            if not any(m.start() < end and start < m.end() for start, end in taken):
                taken.append((m.start(), m.end()))
                out.append((kind, m.group(0)))
    return out
