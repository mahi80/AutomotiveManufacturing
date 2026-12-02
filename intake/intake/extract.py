"""From rows of cells to standard records, guided by a plant's profile.

A profile is a short YAML file that says, for each kind of record the plant sends, which of the plant's own labels and
column headings stand for which field. The rules here do the rest: find the label, take the value beside it, turn it into
the right type, and write down where it came from and how sure the reading is.

This slice is rule-based. `Extractor` is the one seam: a model-based extractor would return the same drafts.

Confidence is a score from the rules below, not a measured probability:
    0.95  the label matched exactly              x 1.0   the value was clean
    0.70  the label matched nearly (a typo)      x 0.9   the value had to be picked out of longer text
                                                 x 0.9   the value stood on the lines below its label
    0.40  a value was there but could not be read as the type the field needs
                                                 x 0.6   the value came from a scan and the model marked it as unsure
"""
from __future__ import annotations

import datetime as dt
import difflib
import re
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

from .dates import find_dates
from .readers import Cell, Document, Part
from .records import TYPES

EXACT, NEAR, UNREADABLE = 0.95, 0.70, 0.40
UNSURE = 0.6                                  # a value read from an image by a model that marked it as doubtful
MODEL_UNSURE = "the model that read the image marked this text as unsure"
SHIFTED = "this row was read from an image with another number of cells than its heading row, so the value may stand under the wrong heading"
TOTALS = {"total", "totals", "grand total", "sum", "subtotal"}
EMPTY = {"", "-", "--", "\u2013", "\u2014"}
NOTHING = {"na", "n a", "nil", "none", "tbd"}


def norm(text: Any) -> str:
    """Lower case, with everything that is not a letter or a digit read as a space. Works for labels in any script."""
    return re.sub(r"[\W_]+", " ", str(text).lower()).strip()


def clean_key(text: Any) -> str:
    """A heading used as a key in a record: no dots and no leading dollar sign, which a document database would misread."""
    return " ".join(str(text).replace(".", " ").split()).lstrip("$") or "?"


# ---------------------------------------------------------------------------------------------- profile
@dataclass
class FieldSpec:
    name: str
    labels: list[str] = field(default_factory=list)
    pattern: Optional[re.Pattern] = None          # pick part of the value
    header: Optional[re.Pattern] = None           # a group of columns chosen by their heading
    named: dict[str, list[str]] = field(default_factory=dict)   # a group of columns: key in the record -> headings

    def match(self, text: Any) -> float:
        return match(text, self.labels)


@dataclass
class TypeSpec:
    name: str
    cues: list[str]
    fields: dict[str, FieldSpec]                  # labels of a form, or the labels above a register that hold for every row
    columns: dict[str, FieldSpec]                 # the columns of a register, or of the table inside a form
    ignore: set[str]
    register: bool

    @property
    def known(self) -> set[str]:
        specs = list(self.fields.values()) + list(self.columns.values())
        return {norm(label) for s in specs for label in s.labels} | {norm(h) for s in specs for hs in s.named.values() for h in hs}


@dataclass
class Profile:
    name: str
    day_first: bool
    types: dict[str, TypeSpec]
    references: dict[str, list[re.Pattern]]


def _spec(name: str, raw: Any) -> FieldSpec:
    if isinstance(raw, str):
        return FieldSpec(name, [raw])
    if isinstance(raw, list):
        return FieldSpec(name, [str(x) for x in raw])
    spec = FieldSpec(name, [raw["labels"]] if isinstance(raw.get("labels"), str) else list(raw.get("labels", [])))
    spec.pattern = re.compile(raw["pattern"], re.I) if "pattern" in raw else None
    spec.header = re.compile(raw["headings"], re.I) if "headings" in raw else None
    columns = raw.get("columns", {})
    spec.named = {clean_key(key): ([v] if isinstance(v, str) else list(v)) for key, v in columns.items()} if isinstance(columns, dict) else {clean_key(c): [c] for c in columns}
    return spec


def load_profile(path: Path) -> Profile:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    types = {}
    for name, body in raw["records"].items():
        if name not in TYPES:
            raise ValueError(f"{path}: '{name}' is not a record type. Known types: {', '.join(TYPES)}")
        register = "columns" in body
        fields = {k: _spec(k, v) for k, v in (body.get("above" if register else "fields") or {}).items()}
        columns = {k: _spec(k, v) for k, v in (body.get("columns" if register else "table") or {}).items()}
        model, rows = TYPES[name].model, TYPES[name].row_model
        for k in fields:
            if k not in model.model_fields:
                raise ValueError(f"{path}: {name} has no field '{k}'")
        for k in columns:
            if k not in (model if register else rows).model_fields:
                raise ValueError(f"{path}: {name} has no column '{k}'")
        types[name] = TypeSpec(name, [norm(c) for c in body.get("cues", [])], fields, columns, {norm(x) for x in body.get("ignore", [])}, register)
    references = {kind: [re.compile(p) for p in patterns] for kind, patterns in (raw.get("references") or {}).items()}
    return Profile(raw.get("name", Path(path).stem), str(raw.get("dates", "day first")).lower().startswith("day"), types, references)


def match(text: Any, labels: list[str]) -> float:
    """How well a piece of text matches one of the labels: exactly, nearly (a typo or a small change of wording) or not at all."""
    if not isinstance(text, str):
        return 0.0
    mine = norm(text)
    best = 0.0
    for label in labels:
        theirs = norm(label)
        if mine == theirs:
            return EXACT
        if min(len(mine), len(theirs)) >= 6 and difflib.SequenceMatcher(None, mine, theirs).ratio() >= 0.88:
            best = NEAR
    return best


# ---------------------------------------------------------------------------------------------- values
def field_kinds(model) -> dict[str, str]:
    """What each field of a record holds: text, int, float, bool, date, floats (a list), counts (a dict) or rows."""
    out = {}
    for name, info in model.model_fields.items():
        base = info.annotation
        if typing.get_origin(base) is typing.Union:
            base = next(a for a in typing.get_args(base) if a is not type(None))
        origin = typing.get_origin(base)
        if origin is list:
            out[name] = "floats" if typing.get_args(base)[0] is float else "rows"
        elif origin is dict:
            out[name] = "counts"
        else:
            out[name] = {str: "text", int: "int", float: "float", bool: "bool", dt.date: "date"}[base]
    return out


_YES = {"yes", "y", "true", "ok", "done", "accepted", "pass", "passed"}
_NO = {"no", "n", "false", "not ok", "nok", "ng", "rejected", "fail", "failed", "nil", "none"}
_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def coerce(value: Any, kind: str, day_first: bool = True) -> tuple[Any, float]:
    """Turn what stood in the cell into the type the field needs. Returns the value and a factor: 1 clean, less if picked out, 0 if unreadable."""
    if value is None or (isinstance(value, str) and (value.strip() in EMPTY or (kind != "text" and norm(value) in NOTHING))):
        return None, 1.0                                              # nothing there, or a dash or "NA" in its place
    if kind == "text":
        if isinstance(value, dt.datetime):
            return value.isoformat(sep=" ", timespec="minutes"), 1.0
        if isinstance(value, (dt.date, dt.time)):
            return value.isoformat()[:5] if isinstance(value, dt.time) else value.isoformat(), 1.0
        if isinstance(value, float) and value.is_integer():
            return str(int(value)), 1.0
        return str(value), 1.0
    if kind == "date":
        if isinstance(value, dt.datetime):
            return value.date(), 1.0
        if isinstance(value, dt.date):
            return value, 1.0
        if isinstance(value, (int, float)) and not isinstance(value, bool) and 20000 < value < 80000:
            return dt.date(1899, 12, 30) + dt.timedelta(days=int(value)), 0.7      # a date stored as Excel's day number
        found = find_dates(str(value), day_first)
        if not found:
            return None, 0.0
        whole = len(found) == 1 and found[0].start == 0 and found[0].end == len(str(value).strip())
        factor = 1.0 if whole else 0.9 if len(found) == 1 else 0.75
        return found[0].date, factor * (0.8 if found[0].style.get("unsure") and not whole else 1.0)
    if kind == "bool":
        if isinstance(value, bool):
            return value, 1.0
        text = norm(value)
        if text in _YES or text in _NO:
            return text in _YES, 1.0
        first = text.split(" ")[0] if text else ""
        return (first in _YES, 0.9) if first in _YES | _NO else (None, 0.0)
    if isinstance(value, bool):
        return None, 0.0
    if isinstance(value, (int, float)):
        if kind == "float":
            return float(value), 1.0
        return (int(value), 1.0) if float(value).is_integer() else (None, 0.0)
    text = str(value).strip()
    numbers = _NUMBER.findall(text)
    if not numbers:
        return None, 0.0
    number = float(numbers[0].replace(",", ""))
    # "5,000" is clean, "5,000 pcs" is a number and its unit, anything else ("4 of 885", "12O") had to be picked out
    factor = 1.0 if text == numbers[0] else 0.95 if re.fullmatch(re.escape(numbers[0]) + r"\s+[^\d\s]{1,12}(?:\s[^\d\s]{1,12})?", text) else 0.6
    if kind == "float":
        return number, factor
    return (int(number), factor) if number.is_integer() else (None, 0.0)


def _raw(value: Any) -> Optional[str]:
    return None if value is None else str(value)[:300]


WORDS = {"date": "a date", "int": "a whole number", "float": "a number", "bool": "yes or no", "text": "text", "floats": "numbers", "counts": "whole numbers"}


def _doubt(score: float, factor: float, kind: str, raw: Any, label: str, below: bool = False) -> Optional[str]:
    """In words, what lowers the confidence of a reading. None when the label matched exactly and the value was clean."""
    if not factor:
        return f"'{str(raw)[:60]}' could not be read as {WORDS[kind]}"
    if score < EXACT:
        return f"the label on the file, '{label}', is close to the label in the profile but not the same"
    if factor < 1:
        return f"the value was picked out of '{str(raw)[:60]}'"
    return "the value was taken from the lines under its label" if below else None


# ---------------------------------------------------------------------------------------------- labels and values
@dataclass
class Draft:
    """One record as read, before it is checked."""
    kind: str
    place: str                                   # where in the file the record stands: a sheet, or the first cell of a row
    data: dict
    fields: list[dict]                           # for every value: where it stood, the label that led to it, the confidence
    extras: list[dict]                           # labels and columns the plant has and the record does not
    borrowed: Optional[str] = None               # the sheet its table of rows stood on, when that is another sheet


def _split(cell: Cell) -> tuple[str, Optional[str]]:
    """'Lot no: M-2228' -> ('Lot no', 'M-2228'). Text without a short label before a colon is returned whole."""
    text = cell.value
    if isinstance(text, str) and ":" in text:
        left, right = text.split(":", 1)
        if 0 < len(left) <= 60 and "\n" not in left:
            return left.strip(), right.strip() or None
    return text, None


def _is_label(cell: Cell, known: set[str]) -> bool:
    return isinstance(cell.value, str) and (norm(cell.value) in known or norm(_split(cell)[0]) in known or cell.value.rstrip().endswith(":"))


def _fields(part: Part, specs: dict[str, FieldSpec], known: set[str], skip: set[int], kinds: dict[str, str], day_first: bool,
            prefix: str = "") -> tuple[dict, list[dict], set[str]]:
    data, notes, used = {}, [], set()
    rows = part.rows
    for name, spec in specs.items():
        best = None
        for i, row in enumerate(rows):
            if i in skip:
                continue
            for j, cell in enumerate(row):
                if not isinstance(cell.value, str):
                    continue
                left, right = _split(cell)
                whole, front = spec.match(cell.value), spec.match(left) if right is not None else 0.0
                score, has_value = max(whole, front), front > whole or j + 1 < len(row)
                if score and (best is None or (score, has_value) > best[:2]):
                    best = (score, has_value, i, j, front > whole)
        if best is None:
            continue
        score, _, i, j, same_cell = best
        label = rows[i][j]
        used.add(label.where)
        raw, where, how, lines = None, label, "in the same cell as the label", []
        if same_cell:
            raw = _split(label)[1]
        elif j + 1 < len(rows[i]):
            where, how = rows[i][j + 1], "to the right of the label"
            used.add(where.where)
            raw = None if _is_label(where, known) else where.value
        else:
            lines, k = [], i + 1
            while k < len(rows) and len(rows[k]) == 1 and len(lines) < 20:
                below = rows[k][0]
                if below.head or _is_label(below, known) or k in skip:
                    break
                if below.gap and not lines and label.value.rstrip().endswith(":"):
                    break                                             # "Label:" and then a blank line: the box is empty
                if below.gap and lines and _split(below)[1] is not None and len(_split(below)[0].split()) <= 5:
                    break                                             # after a blank line, "Raised by: ..." is a new entry, not more of this one
                lines.append(below)
                k += 1
            if lines:
                where, how = lines[0], "on the lines below the label"
                used.update(line.where for line in lines)
                raw = "".join((" " if line.wrapped else "\n") + str(line.value) for line in lines)[1:]
        if raw is not None and spec.pattern:
            hit = spec.pattern.search(str(raw))
            raw = (hit.group(1) if hit.groups() else hit.group(0)).strip() if hit else None
        if raw is None:
            continue                                                  # the label is there and its box is empty
        value, factor = coerce(raw, kinds[name], day_first)
        if value is None and factor:
            continue                                                  # a dash or "NA" in the box
        below = how.startswith("on the lines")
        unsure = where.unsure or any(line.unsure for line in lines)
        confidence = score * factor * (0.9 if below else 1.0) * (UNSURE if unsure else 1.0) if factor else UNREADABLE
        written = label.value if not same_cell else _split(label)[0]
        data[name] = value
        notes.append({"path": prefix + name, "where": part.place(where), "label": written, "raw": _raw(raw), "confidence": round(confidence, 2), "how": how,
                      "doubt": MODEL_UNSURE if unsure and factor else _doubt(score, factor, kinds[name], raw, written, below)})
    return data, notes, used


def _loose(part: Part, used: set[str], known: set[str], ignore: set[str], skip: set[int]) -> list[dict]:
    """What no field of the record took: label and value pairs, and the text under a heading the record has no field for.

    Text that stands under no label and no heading (a title, a footnote) is not carried over. The original is kept.
    """
    extras, used, rows = [], set(used), part.rows
    for i, row in enumerate(rows):
        if i in skip:
            continue
        if len(row) == 1 and row[0].head and row[0].where not in used and norm(row[0].value) not in ignore:
            lines, k = [], i + 1
            while k < len(rows) and k not in skip and len(rows[k]) == 1 and len(lines) < 20:
                below = rows[k][0]
                if below.head or below.where in used or not isinstance(below.value, str) or _is_label(below, known):
                    break
                lines.append(below)
                k += 1
            if lines:
                used.update(line.where for line in lines)
                text = "".join((" " if line.wrapped else "\n") + line.value for line in lines)[1:]
                extras.append({"label": row[0].value, "value": text, "where": part.place(lines[0])})
            continue
        j = 0
        while j < len(row):
            cell = row[j]
            j += 1
            if cell.where in used or not isinstance(cell.value, str) or cell.head:
                continue
            left, right = _split(cell)
            beside = row[j] if j < len(row) and row[j].where not in used else None
            pair_follows = beside is not None and isinstance(beside.value, str) and (_split(beside)[1] is not None or norm(beside.value) in known)
            if right is not None and (beside is None or pair_follows):
                label, value, where = left, right, cell               # "Label: value" in one cell
            elif beside is not None and len(cell.value) <= 100:
                label, value, where = cell.value, beside.value, beside
                j += 1
            else:
                continue
            if value is not None and norm(label) not in ignore:
                extras.append({"label": label, "value": coerce(value, "text")[0], "where": part.place(where)})
    return extras


# ---------------------------------------------------------------------------------------------- tables
@dataclass
class Table:
    part: Part
    header: int                                   # index of the heading row
    single: dict[str, list[tuple[int, float, str]]]            # field -> (column, score, heading as written)
    groups: dict[str, list[tuple[int, str, float]]]            # field -> (column, key, score)
    other: dict[int, str]                         # columns no field takes
    last: int = 0                                 # index of the last row read

    @property
    def hits(self) -> int:
        return len(self.single) + len(self.groups)


def find_table(part: Part, columns: dict[str, FieldSpec], key: str, ignore: set[str], need: int = 2) -> Optional[Table]:
    best = None
    for i, row in enumerate(part.rows):
        single, groups, other = {}, {}, {}
        for cell in row:
            if not isinstance(cell.value, (str, int)) or isinstance(cell.value, bool):
                continue
            text, options = str(cell.value), []                       # (score, field, key or None)
            for name, spec in columns.items():
                if spec.header and spec.header.search(text.strip()):
                    options.append((EXACT, name, clean_key(text)))
                options += [(score, name, label) for label, headings in spec.named.items() if (score := match(text, headings))]
                if spec.labels and (score := spec.match(text)):
                    options.append((score, name, None))
            if options:
                score, name, label = max(options, key=lambda o: o[0])
                if label is None:
                    single.setdefault(name, []).append((cell.col, score, text))
                else:
                    groups.setdefault(name, []).append((cell.col, label, score))
            elif norm(text) not in ignore:
                other[cell.col] = text
        table = Table(part, i, single, groups, other)
        if key in single and table.hits >= need and (best is None or table.hits > best.hits):
            best = table
    return best


def read_table(table: Table, kinds: dict[str, str], key: str, day_first: bool, path: str = "", labels: Optional[set[str]] = None,
               by_position: bool = False) -> list[dict]:
    """Rows under the heading row, down to the end of the table. Each: {'row', 'data', 'fields', 'extras', 'first'}.

    A register may have a few empty rows in it. A table inside a form (labels given) ends at the first empty row, or at
    the first row that begins with one of the form's labels: what follows is the rest of the form.

    by_position: the table was transcribed from an image, so a cell's column is only its place in the row. A row with
    another number of cells than the heading row may have its values under the wrong headings: all of them are doubted.
    """
    part, out, misses = table.part, [], 0
    wanted = {c for cols in table.single.values() for c, _, _ in cols} | {c for cols in table.groups.values() for c, _, _ in cols} | set(table.other)
    for i in range(table.header + 1, len(part.rows)):
        cells = {c.col: c for c in part.rows[i]}
        first = next((cells[c] for c, _, _ in table.single[key] if c in cells and cells[c].value is not None), None)
        filled = sum(1 for c in wanted if c in cells and cells[c].value is not None)
        starts_with_label = bool(part.rows[i]) and isinstance(part.rows[i][0].value, str) and norm(_split(part.rows[i][0])[0]) in (labels or ())
        if labels is not None and (starts_with_label or (out and not filled)):
            break
        if first is None or filled < 2 or norm(first.value) in TOTALS:
            misses += 1
            if misses >= 5:
                break
            continue
        misses, table.last = 0, i
        data, notes, extras = {}, [], []
        prefix = f"{path}[{len(out)}]." if path else ""
        for name, cols in table.single.items():
            hit = next(((cells[c], score, heading) for c, score, heading in cols if c in cells and cells[c].value is not None), None)
            if hit is None:
                continue
            cell, score, heading = hit
            value, factor = coerce(cell.value, kinds[name], day_first)
            if value is None and factor:
                continue
            data[name] = value
            notes.append({"path": prefix + name, "where": part.place(cell), "label": heading, "raw": _raw(cell.value),
                          "confidence": round(score * factor * (UNSURE if cell.unsure else 1.0) if factor else UNREADABLE, 2), "how": "in the column under the heading",
                          "doubt": MODEL_UNSURE if cell.unsure and factor else _doubt(score, factor, kinds[name], cell.value, heading)})
        for name, cols in table.groups.items():
            got, worst, places, doubt = ([] if kinds[name] == "floats" else {}), 1.0, [], None
            for c, label, score in sorted(cols):
                if c not in cells or cells[c].value is None:
                    continue
                value, factor = coerce(cells[c].value, "float" if kinds[name] == "floats" else "int", day_first)
                sure = score * factor * (UNSURE if cells[c].unsure else 1.0) if factor else UNREADABLE
                if sure < worst:
                    worst, doubt = sure, MODEL_UNSURE if cells[c].unsure and factor else _doubt(score, factor, kinds[name], cells[c].value, label)
                places.append(cells[c])
                if value is not None and kinds[name] == "floats":
                    got.append(value)
                elif value is not None:
                    got[label] = value
            if places:
                data[name] = got
                where = part.place(places[0]) + (f" to {places[-1].where}" if len(places) > 1 else "")
                notes.append({"path": prefix + name, "where": where, "label": ", ".join(label for _, label, _ in sorted(cols))[:120],
                              "raw": _raw(", ".join(str(p.value) for p in places)), "confidence": round(worst, 2), "how": "in the columns under these headings",
                              "doubt": doubt})
        for c, heading in table.other.items():
            if c in cells and cells[c].value is not None:
                extras.append({"label": prefix + heading, "value": coerce(cells[c].value, "text")[0], "where": part.place(cells[c])})
        if by_position and len(part.rows[i]) != len(part.rows[table.header]):
            for note in notes:
                note.update(confidence=min(note["confidence"], round(EXACT * UNSURE, 2)), doubt=SHIFTED)
        out.append({"row": i, "data": data, "fields": notes, "extras": extras, "first": first})
    return out


# ---------------------------------------------------------------------------------------------- which record is it
@dataclass
class Guess:
    kind: Optional[str]
    score: float
    why: str
    table: Optional[Table] = None


def classify(part: Part, profile: Profile) -> Guess:
    """Decide what a sheet or a document is, from the labels it shows. Titles help to choose; they are never enough alone."""
    text = norm(" ".join(str(c.value) for row in part.rows[:8] for c in row if isinstance(c.value, str)))
    guesses = []
    for name, spec in profile.types.items():
        cue = any(c and c in text for c in spec.cues)
        if spec.register:
            table = find_table(part, spec.columns, TYPES[name].row_key, spec.ignore, need=3)
            if table is None:
                continue
            hits, total = table.hits, len(spec.columns)
        else:
            table = None
            labels = {norm(_split(c)[0]) for row in part.rows for c in row if isinstance(c.value, str)} | {norm(c.value) for row in part.rows for c in row if isinstance(c.value, str)}
            hits = sum(1 for f in spec.fields.values() if any(norm(label) in labels for label in f.labels))
            total = len(spec.fields)
            if hits < min(3, total):
                continue
        guesses.append(Guess(name, hits / total + (0.25 if cue else 0), f"{hits} of {total} {'columns' if spec.register else 'labels'} found" + (", and the title fits" if cue else ""), table))
    if not guesses:
        return Guess(None, 0.0, "No record type of this plant's profile fits: fewer than 3 of its labels or column headings were found.")
    guesses.sort(key=lambda g: -g.score)
    if len(guesses) > 1 and guesses[0].score - guesses[1].score < 0.1:
        guesses[0].why += f". It could also be {guesses[1].kind.replace('_', ' ')}"
    return guesses[0]


# ---------------------------------------------------------------------------------------------- the extractor
class Extractor:
    """Rules and a profile. A model-based extractor would offer the same method and return the same drafts."""

    name = "rules"

    def __init__(self, profile: Profile):
        self.profile = profile

    def read(self, document: Document) -> tuple[list[Draft], list[dict]]:
        """Returns the records found, and for each part of the file what it was taken to be and why."""
        drafts, parts = [], []
        self._by_position = document.scanned > 0
        guesses = [classify(part, self.profile) for part in document.parts]
        spare = [part for part, guess in zip(document.parts, guesses) if guess.kind is None]
        for part, guess in zip(document.parts, guesses):
            if guess.kind is None:
                parts.append({"part": part.name, "record_type": None, "why": guess.why, "records": 0})
                continue
            found = self._register(part, guess) if self.profile.types[guess.kind].register else [self._form(part, guess, spare)]
            drafts += found
            parts.append({"part": part.name, "record_type": guess.kind, "why": guess.why, "records": len(found)})
        borrowed = {d.borrowed: d for d in drafts if d.borrowed}
        for entry in parts:
            if entry["record_type"] is None and entry["part"] in borrowed:
                entry.update(rows_of=borrowed[entry["part"]].kind, why=f"Read as the table of rows of the record on the sheet {borrowed[entry['part']].place}.")
        return drafts, parts

    def _form(self, part: Part, guess: Guess, spare: list[Part]) -> Draft:
        spec, kind = self.profile.types[guess.kind], TYPES[guess.kind]
        kinds = field_kinds(kind.model)
        table, rows, skip = None, [], set()
        if spec.columns and kind.rows:
            for candidate in [part] + spare:                         # the rows may stand on a sheet of their own
                table = find_table(candidate, spec.columns, kind.row_key, spec.ignore)
                if table:
                    break
        if table:
            form_labels = {norm(label) for f in spec.fields.values() for label in f.labels}
            rows = read_table(table, field_kinds(kind.row_model), kind.row_key, self.profile.day_first, kind.rows, form_labels, self._by_position)
            if table.part is part:
                skip = set(range(table.header, max(table.last, table.header) + 1))
        data, notes, used = _fields(part, spec.fields, spec.known, skip, kinds, self.profile.day_first)
        extras = _loose(part, used, spec.known, spec.ignore, skip)
        if rows:
            data[kind.rows] = [r["data"] for r in rows]
            notes += [n for r in rows for n in r["fields"]]
            extras += [e for r in rows for e in r["extras"]]
        return Draft(guess.kind, part.name, data, notes, extras, table.part.name if table and table.part is not part else None)

    def _register(self, part: Part, guess: Guess) -> list[Draft]:
        spec, kind = self.profile.types[guess.kind], TYPES[guess.kind]
        kinds, table = field_kinds(kind.model), guess.table
        rows = read_table(table, kinds, kind.row_key, self.profile.day_first, by_position=self._by_position)
        skip = set(range(table.header, len(part.rows)))
        above, notes, used = _fields(part, spec.fields, spec.known, skip, kinds, self.profile.day_first)
        around = _loose(part, used, spec.known, spec.ignore, skip)    # what stands above the table holds for every row
        return [Draft(guess.kind, part.place(r["first"]), {**above, **r["data"]}, notes + r["fields"], around + r["extras"]) for r in rows]
