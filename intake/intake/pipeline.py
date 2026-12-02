"""The run: every file in a plant's folder is kept, read, turned into records, checked, coded and linked.

    receive   keep the original under its hash; the same content twice is one file
    read      rows of cells, or parked with a reason (a scan, an old format, a damaged file)
    sort      which record is each sheet or document, from the labels it shows
    extract   the standard record, with the place of every value and how sure the reading is
    check     does the record agree with itself
    review    a record goes to a person when a required field is missing, a reading is unsure or a check failed,
              and, unless the plant set otherwise, whenever it was read from a scan by a model
    code      the coded copy, from the plant's code book; anything that may be left behind blocks release
    link      cases: problem records that share a lot or a document number, with the routine records of those lots

Everything here runs at the plant. Only coded copies that a person approved are written out by `export`.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Optional

from . import checks, readers
from .anonymise import CodeBook
from .extract import Draft, Extractor, Profile, coerce, field_kinds, load_profile
from .link import build_cases
from .ocr import Engine, PageReader
from .records import REVIEW_BELOW, TYPES, record_id
from .store import Store, content_hash, now_text


def spoken(path: str) -> str:
    """'readings[0].lower' -> 'Readings row 1, lower'."""
    return re.sub(r"\[(\d+)\]\.", lambda m: f" row {int(m.group(1)) + 1}, ", path).replace("_", " ").capitalize()


FROM_A_SCAN = "Read from an image by a model: compare it with the original before it is used"


def review_reasons(kind: str, data: dict, fields: list[dict], found: list[dict], source: Optional[dict] = None) -> list[str]:
    """Why a record needs a person. An empty list means it was read cleanly."""
    reasons = [FROM_A_SCAN] if (source or {}).get("scan") == "all" else []
    reasons += [f"{spoken(name)} is needed and was not found" for name in TYPES[kind].required if data.get(name) in (None, "", [])]
    reasons += [f"{spoken(note['path'])} is unsure ({note['confidence']:.2f}): {note.get('doubt') or 'the reading is doubtful'}"
                for note in fields if note["confidence"] < REVIEW_BELOW]
    reasons += [f"The record does not agree with itself: {c['detail']} (check: {c['name']})" for c in found if not c["ok"] and c["level"] == "fail"]
    return reasons


def finish(draft: Draft, plant: str, source: dict, when: str) -> dict:
    """A draft becomes a record: validated against its type, checked, and marked for review if anything is doubtful."""
    kind = TYPES[draft.kind]
    data = kind.model(**draft.data).model_dump(mode="json")
    found = checks.run(draft.kind, data)
    reasons = review_reasons(draft.kind, data, draft.fields, found, source)
    return {
        "_id": record_id(plant, draft.kind, data, source["sha"], draft.place),
        "record_id": record_id(plant, draft.kind, data, source["sha"], draft.place),
        "plant": plant, "record_type": draft.kind, "family": kind.family, "kit_format": kind.kit_format,
        "source": {**source, "place": draft.place},
        "data": data, "fields": draft.fields, "extras": draft.extras, "checks": found,
        "status": "needs_review" if reasons else "ok", "review_reasons": reasons, "extracted_at": when,
    }


def run(folder: Path, plant: str, profile_path: Path, codebook_path: Path, store: Store, now: Optional[dt.datetime] = None,
        ocr: Optional[Engine] = None) -> dict:
    """Process every file under the folder for one plant. Running it again changes nothing that has not changed.

    ocr: the vision model that may read scans and photos. Without it they are kept and parked.
    """
    profile, codebook = load_profile(profile_path), CodeBook.load(codebook_path)
    if codebook.plant != plant:
        raise ValueError(f"The code book is for plant {codebook.plant}, the run is for {plant}.")
    if not Path(folder).is_dir():
        raise ValueError(f"No such folder: {folder}")
    extractor, when, tally, in_run, made, tokens = Extractor(profile), now_text(now), Counter(), {}, set(), Counter()
    paths = sorted(p for p in Path(folder).rglob("*") if p.is_file() and not p.name.startswith((".", "~$")))
    for path in paths:
        sha = store.keep(path)
        name = path.relative_to(folder).as_posix()
        tally["files"] += 1
        if sha in in_run:
            store.files.update_one({"_id": sha}, {"$addToSet": {"names": name}})
            tally["the same content again"] += 1
            continue
        in_run[sha] = name
        entry = {"plant": plant, "ext": path.suffix.lower(), "size": path.stat().st_size, "last_seen": when, "reader": None, "notes": [], "parts": [], "records": 0,
                 "model": None}
        source = {"sha": sha, "name": name}
        pages = PageReader(ocr, store.transcripts, sha) if ocr else None
        try:
            document = readers.read(path, pages)
            drafts, parts = extractor.read(document)
            if document.scanned:                                      # which model saw this file, and whether its records wait for a person
                source.update(scan=ocr.confirm, model=ocr.name)
                entry["model"] = ocr.name
        except readers.Parked as parked:
            entry.update(status=parked.status, reason=parked.reason)
            tally[f"parked: {parked.status.replace('_', ' ')}"] += 1
        except Exception as problem:                                  # a file the code did not foresee must not stop the folder
            entry.update(status="failed", reason=f"The file could not be worked through: {type(problem).__name__}: {problem}"[:300])
            tally["parked: failed"] += 1
        else:
            entry.update(reader=document.reader, notes=list(document.notes), parts=parts, records=len(drafts))
            if drafts:
                entry.update(status="read", reason=None)
                tally["read"] += 1
                for draft in drafts:
                    try:
                        record = finish(draft, plant, {**source, "reader": document.reader}, when)
                    except Exception as problem:
                        entry["notes"].append(f"A record at {draft.place} could not be built: {type(problem).__name__}: {problem}"[:300])
                        entry["records"] -= 1
                        tally["records failed"] += 1
                        continue
                    if record["_id"] in made:                         # a second record with the same number in one run: keep both, and ask
                        record["_id"] = record["record_id"] = hashlib.sha1(f"{record['_id']}|{sha}|{draft.place}".encode()).hexdigest()[:16]
                        record["review_reasons"].append("Another record read in this run has the same number or key; check whether they are one record")
                        record["status"] = "needs_review"
                    made.add(record["_id"])
                    tally[f"records {store.save_record(record)}"] += 1
            else:
                entry.update(status="unclassified", reason=" ".join(sorted({p["why"] for p in parts})))
                tally["parked: unclassified"] += 1
        if pages:
            tally.update({key: n for key, n in (("pages read by the model", pages.sent), ("pages taken from an earlier reading", pages.reused)) if n})
            for side in ("in", "out"):
                tokens[side] += pages.usage[side]
        store.files.update_one({"_id": sha}, {"$set": entry, "$addToSet": {"names": name}, "$setOnInsert": {"first_seen": when}}, upsert=True)
    counts = refresh(store, plant, profile, codebook)
    summary = {"plant": plant, "folder": str(folder), "at": when, **dict(tally), **counts}
    if ocr:
        summary.update({"model": ocr.name, "tokens sent to the model": tokens["in"], "tokens the model wrote": tokens["out"]})
    store.plants.replace_one({"_id": plant}, {"_id": plant, "profile": str(Path(profile_path).resolve()), "codebook": str(Path(codebook_path).resolve()),
                                              "profile_name": profile.name, "last_run": summary}, upsert=True)
    return summary


def refresh(store: Store, plant: str, profile: Profile, codebook: CodeBook, only: Optional[str] = None) -> dict:
    """Recode the plant's records (or one of them) and rebuild its cases."""
    records = list(store.records.find({"plant": plant}))
    for record in records:
        if only is None or record["_id"] == only:
            coded = codebook.record(record)
            store.save_coded(coded, blocked=record["status"] == "needs_review" or bool(coded["left_behind"]))
    cases = build_cases(records, profile, plant)
    store.cases.delete_many({"plant": plant})
    if cases:
        store.cases.insert_many(cases)
    status = Counter(r["status"] for r in records)
    release = Counter(c["release"] for c in store.coded.find({"plant": plant}))
    return {"records": len(records), "ok": status["ok"], "needs review": status["needs_review"], "reviewed": status["reviewed"],
            "cases": len(cases), "cases with more than one record": sum(1 for c in cases if len(c["records"]) > 1),
            "release blocked": release["blocked"], "release ready": release["ready"], "release approved": release["approved"]}


# ---------------------------------------------------------------------------------------------- a person's work
def _tools(store: Store, plant: str) -> tuple[Profile, CodeBook]:
    entry = store.plants.find_one({"_id": plant})
    return load_profile(Path(entry["profile"])), CodeBook.load(Path(entry["codebook"]))


def correct(store: Store, record_id_: str, path: str, text: str, by: str) -> dict:
    """A person replaces one value. The old value stays in the record's history."""
    record = store.records.find_one({"_id": record_id_})
    kind = TYPES[record["record_type"]]
    kinds = field_kinds(kind.model)
    if kinds.get(path) not in ("text", "int", "float", "bool", "date"):
        raise ValueError(f"'{path}' cannot be corrected on this page.")
    profile, codebook = _tools(store, record["plant"])
    value, factor = coerce(text.strip() or None, kinds[path], profile.day_first)
    if text.strip() and not factor:
        raise ValueError(f"'{text.strip()}' cannot be read as {'a date' if kinds[path] == 'date' else 'a number' if kinds[path] in ('int', 'float') else 'yes or no'}.")
    store.archive(record)
    old = record["data"].get(path)
    data = kind.model(**{**record["data"], path: value}).model_dump(mode="json")
    note = {"path": path, "where": f"typed by {by}", "label": None, "raw": text.strip() or None, "confidence": 1.0, "how": "corrected by a person", "doubt": None}
    fields = [n for n in record["fields"] if n["path"] != path] + ([note] if text.strip() else [])
    found = checks.run(record["record_type"], data)
    reasons = review_reasons(record["record_type"], data, fields, found, record["source"])
    record.update(data=data, fields=fields, checks=found, review_reasons=reasons, edited=True, version=record["version"] + 1,
                  status="reviewed" if record["status"] == "reviewed" else "needs_review" if reasons else "ok")
    record["content_hash"] = content_hash(record)
    store.records.replace_one({"_id": record["_id"]}, record)
    store.log(record["_id"], by, "corrected", path=path, old=old, new=data.get(path))
    refresh(store, record["plant"], profile, codebook, only=record["_id"])
    return record


def confirm(store: Store, record_id_: str, by: str) -> dict:
    """A person has compared the record with its source and takes it as it stands."""
    record = store.records.find_one({"_id": record_id_})
    store.records.update_one({"_id": record_id_}, {"$set": {"status": "reviewed", "reviewed_by": by, "reviewed_at": now_text()}})
    store.log(record_id_, by, "confirmed", reasons=record["review_reasons"])
    refresh(store, record["plant"], *_tools(store, record["plant"]), only=record_id_)
    return store.records.find_one({"_id": record_id_})


def approve(store: Store, record_id_: str, by: str) -> dict:
    """A person approves the coded copy for release. Possible only when nothing blocks it."""
    coded = store.coded.find_one({"record_id": record_id_})
    if coded["release"] != "ready":
        raise ValueError("This record cannot be approved: it is still blocked." if coded["release"] == "blocked" else "Already approved.")
    store.coded.update_one({"_id": coded["_id"]}, {"$set": {"release": "approved", "approved_by": by, "approved_at": now_text()}})
    store.log(record_id_, by, "approved for release")
    return store.coded.find_one({"_id": coded["_id"]})


def export(store: Store, out: Path, plant: Optional[str] = None) -> dict:
    """Write what may leave: the approved coded copies, and which of them belong to one case. Nothing else."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    query = {"release": "approved", **({"plant": plant} if plant else {})}
    approved = list(store.coded.find(query).sort("_id", 1))
    outside = {c["record_id"]: c["_id"] for c in approved}
    with open(out / "records.jsonl", "w", encoding="utf-8") as handle:
        for c in approved:
            line = {"id": c["_id"], **{k: c[k] for k in ("plant", "record_type", "family", "kit_format", "data", "extras", "checks")}}
            handle.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
    cases = 0
    with open(out / "cases.jsonl", "w", encoding="utf-8") as handle:
        for case in store.cases.find({"plant": plant} if plant else {}).sort("_id", 1):
            members = [{"id": outside[r["record_id"]], "record_type": r["record_type"], "role": r["role"]} for r in case["records"] if r["record_id"] in outside]
            if len(members) > 1:
                cases += 1
                handle.write(json.dumps({"plant": case["plant"], "records": members}, ensure_ascii=False, sort_keys=True) + "\n")
    held = store.coded.count_documents({"release": {"$ne": "approved"}, **({"plant": plant} if plant else {})})
    return {"records written": len(approved), "cases written": cases, "records held back": held, "folder": str(out)}
