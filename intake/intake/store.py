"""Where things are kept: originals on disk under their content hash, everything else in MongoDB.

    files     one entry for every file received, read or not: names, hash, what it was taken to be, why it was parked
    records   the standard records as read at the plant, with the place every value came from
    versions  earlier states of a record that changed
    coded     the coded copy of each record: the only thing that may leave, and only once a person approves it
    cases     records linked by lot and document number
    reviews   who corrected, confirmed or approved what, and when
    plants    the profile and code book each plant is read with, and its last run
    transcripts  what a vision model read from each page of a scan, so that a page is sent to the model once

`memory://` gives a database in memory (mongomock) for tests and the demo. Anything else is a MongoDB address.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
from pathlib import Path
from typing import Optional

DEFAULT_DB = "mongodb://localhost:27017/assay_intake"


def now_text(now: Optional[dt.datetime] = None) -> str:
    return (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")


def content_hash(record: dict) -> str:
    return hashlib.sha1(json.dumps([record["data"], record["extras"]], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Store:
    def __init__(self, uri: str = DEFAULT_DB, data_dir: Path = Path("data")):
        if uri.startswith("memory://"):
            import mongomock
            self.client = mongomock.MongoClient()
            self.db = self.client["assay_intake"]
        else:
            from pymongo import MongoClient
            self.client = MongoClient(uri, serverSelectionTimeoutMS=3000)
            self.db = self.client.get_default_database(default="assay_intake")
            self.client.admin.command("ping")                         # fail now, with a clear error, if no server answers
        self.uri, self.data_dir = uri, Path(data_dir)
        for name in ("files", "records", "versions", "coded", "cases", "reviews", "plants", "transcripts"):
            setattr(self, name, self.db[name])
        for collection in (self.files, self.records, self.coded, self.cases):
            collection.create_index("plant")
        self.records.create_index([("plant", 1), ("record_type", 1), ("status", 1)])
        self.records.create_index("source.sha")
        self.versions.create_index("record_id")
        self.reviews.create_index("record_id")
        self.transcripts.create_index("sha")

    # ------------------------------------------------------------------------------------------ originals
    def keep(self, path: Path) -> str:
        """Copy the original into the store under its SHA-256. The same content is kept once, whatever it is called."""
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
        sha = digest.hexdigest()
        target = self.original(sha, path.suffix.lower())
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        return sha

    def original(self, sha: str, ext: str) -> Path:
        return self.data_dir / "originals" / sha[:2] / f"{sha}{ext}"

    # ------------------------------------------------------------------------------------------ records
    def save_record(self, record: dict) -> str:
        """Insert or update one record. Returns new, same, changed or kept (a person had worked on it)."""
        record["content_hash"] = content_hash(record)
        old = self.records.find_one({"_id": record["_id"]})
        if old is None:
            record["version"] = 1
            self.records.insert_one(record)
            return "new"
        if old["status"] == "reviewed" or old.get("edited"):
            return "kept"
        if old["content_hash"] == record["content_hash"] and old["fields"] == record["fields"]:
            return "same"
        self.archive(old)
        record["version"] = old["version"] + 1
        self.records.replace_one({"_id": record["_id"]}, record)
        return "changed"

    def archive(self, old: dict) -> None:
        self.versions.replace_one({"_id": f"{old['_id']}:{old['version']}"}, {**old, "_id": f"{old['_id']}:{old['version']}", "record_id": old["_id"]}, upsert=True)

    def save_coded(self, coded: dict, blocked: bool) -> None:
        """Keep the coded copy. An approval stands only while the coded content is unchanged."""
        old = self.coded.find_one({"_id": coded["_id"]})
        unchanged = old is not None and old["data"] == coded["data"] and old["extras"] == coded["extras"]
        if unchanged and old.get("release") == "approved" and not blocked:
            coded.update(release="approved", approved_by=old.get("approved_by"), approved_at=old.get("approved_at"))
        else:
            coded["release"] = "blocked" if blocked else "ready"
        self.coded.replace_one({"_id": coded["_id"]}, coded, upsert=True)

    def log(self, record_id: str, by: str, action: str, **what) -> None:
        self.reviews.insert_one({"record_id": record_id, "by": by, "action": action, "at": now_text(), **what})
