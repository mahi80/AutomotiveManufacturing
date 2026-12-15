"""Shared pieces for the real data connectors: address checks, secret encryption, and the raw landing store.

Address checks: a connector only reaches public addresses. Loopback, private, link-local (including cloud metadata),
multicast and reserved addresses are refused, unless ALLOW_PRIVATE_CONNECTORS=1 (a plant network reached over a
VPN or a private link, or local development).

Secrets: passwords, keys and tokens are encrypted with Fernet under a key from CONNECTOR_KEY (or SESSION_SECRET) and
are never sent back to the browser.

Raw store: whatever a connector pulls is kept as received, one JSON document per row, tagged with workspace, plant,
connector, item and batch. MongoDB when MONGO_URL is set; otherwise the app's own database (JSONB in PostgreSQL).
"""
from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import os
import socket
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

from cryptography.fernet import Fernet, InvalidToken


class ConnectorError(Exception):
    """A failure to show the user as it is: what went wrong and, when known, how to fix it."""


# ---------------------------------------------------------------- addresses

def _private_ok() -> bool:
    return os.environ.get("ALLOW_PRIVATE_CONNECTORS", "") == "1"


def check_host(host: str, port: int | None = None) -> None:
    if not host:
        raise ConnectorError("No host in the address.")
    if _private_ok():
        return
    try:
        infos = socket.getaddrinfo(host, port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise ConnectorError(f"Cannot resolve {host}. Check the address.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            raise ConnectorError(f"{host} resolves to a private address ({ip}). A plant system on a private network is reached through a VPN "
                                 "or a gateway with a public address; ask us to enable private addresses for your deployment.")


def check_url(url: str, schemes=("https", "http")) -> str:
    u = urlparse(url.strip())
    if u.scheme not in schemes:
        raise ConnectorError(f"The address must start with {' or '.join(s + '://' for s in schemes)}.")
    check_host(u.hostname or "", u.port)
    return url.strip().rstrip("/")


# ---------------------------------------------------------------- secrets

def _fernet() -> Fernet:
    seed = os.environ.get("CONNECTOR_KEY") or os.environ.get("SESSION_SECRET") or "dev-only-key"
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("qinv-connectors:" + seed).encode()).digest()))


def seal(secrets: dict) -> str:
    return _fernet().encrypt(json.dumps(secrets).encode()).decode()


def unseal(token: str | None) -> dict:
    if not token:
        return {}
    try:
        return json.loads(_fernet().decrypt(token.encode()))
    except (InvalidToken, ValueError):
        raise ConnectorError("The saved credentials cannot be read (the encryption key changed). Enter them again.")


# ---------------------------------------------------------------- rows

def flat(v):
    """A value that fits in a table cell and in JSON."""
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, bytes):
        return base64.b64encode(v[:2048]).decode()
    if isinstance(v, (list, tuple)):
        return [flat(x) for x in v][:200]
    if isinstance(v, dict):
        return {str(k): flat(x) for k, x in list(v.items())[:200]}
    return str(v)


def table(rows: list[dict], limit: int) -> dict:
    rows = [{str(k): flat(v) for k, v in r.items()} for r in rows[:limit]]
    cols: list[str] = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    return {"columns": cols[:60], "rows": rows, "count": len(rows)}


# ---------------------------------------------------------------- raw store

class RawStore:
    """Schemaless landing store: MongoDB when MONGO_URL is set, else the app database (JSONB in PostgreSQL)."""

    def __init__(self):
        self.url = os.environ.get("MONGO_URL", "").strip()
        self._mongo = None

    @property
    def backend(self) -> str:
        if self.url:
            return "mongodb"
        from ..plantdb import pg
        return "postgresql-jsonb" if pg() else "sqlite-json"

    def _col(self):
        if self._mongo is None:
            from pymongo import MongoClient
            client = MongoClient(self.url, serverSelectionTimeoutMS=8000, appname="qinv")
            db = client.get_default_database(default=os.environ.get("MONGO_DB", "qinv"))
            self._mongo = db["raw_records"]
            self._mongo.create_index([("scope", 1), ("batch", 1)])
        return self._mongo

    def _ensure_sql(self):
        from ..plantdb import pg, write
        kind = "JSONB" if pg() else "TEXT"
        ts = "TIMESTAMP" if pg() else "TEXT"
        write(f"CREATE TABLE IF NOT EXISTS qi_app.raw_records (scope TEXT, connector_id TEXT, connector TEXT, item TEXT, batch TEXT, fetched_at {ts}, payload {kind})", {})

    def save(self, scope: str, connector_id: str, connector: str, item: str, rows: list[dict]) -> dict:
        batch = "RB-" + uuid.uuid4().hex[:10]
        now = datetime.now(timezone.utc).replace(microsecond=0)
        if self.url:
            docs = [{"scope": scope, "connector_id": connector_id, "connector": connector, "item": item, "batch": batch, "fetched_at": now, "payload": r} for r in rows]
            if docs:
                self._col().insert_many(docs)
        else:
            from sqlalchemy import text
            from ..plantdb import engine, pg
            self._ensure_sql()
            cast = "CAST(:p AS JSONB)" if pg() else ":p"
            with engine().begin() as c:
                c.execute(text(f"INSERT INTO qi_app.raw_records VALUES (:s, :ci, :cn, :it, :b, :t, {cast})"),
                          [{"s": scope, "ci": connector_id, "cn": connector, "it": item, "b": batch, "t": now if pg() else now.isoformat(), "p": json.dumps(r)} for r in rows])
        return {"batch": batch, "stored": len(rows), "backend": self.backend, "fetched_at": now.isoformat()}

    def batches(self, scope: str) -> list[dict]:
        if self.url:
            agg = self._col().aggregate([{"$match": {"scope": scope}}, {"$group": {"_id": "$batch", "n": {"$sum": 1}, "item": {"$first": "$item"},
                                         "connector": {"$first": "$connector"}, "at": {"$first": "$fetched_at"}}}, {"$sort": {"at": -1}}, {"$limit": 50}])
            return [{"batch": a["_id"], "rows": a["n"], "item": a["item"], "connector": a["connector"], "fetched_at": a["at"].isoformat()} for a in agg]
        from ..plantdb import read
        try:
            self._ensure_sql()
            rows = read("SELECT batch, connector, item, MIN(fetched_at) AS at, COUNT(*) AS n FROM qi_app.raw_records WHERE scope = :s GROUP BY batch, connector, item ORDER BY at DESC",
                        {"s": scope}, 50)[1]
        except Exception:
            return []
        return [{"batch": r["batch"], "rows": r["n"], "item": r["item"], "connector": r["connector"], "fetched_at": str(r["at"])} for r in rows]

    def sample(self, scope: str, batch: str, limit: int = 50) -> list[dict]:
        if self.url:
            return [d["payload"] for d in self._col().find({"scope": scope, "batch": batch}, {"payload": 1}).limit(limit)]
        from ..plantdb import read
        rows = read("SELECT payload FROM qi_app.raw_records WHERE scope = :s AND batch = :b", {"s": scope, "b": batch}, limit)[1]
        return [r["payload"] if isinstance(r["payload"], dict) else json.loads(r["payload"]) for r in rows]

    def rows(self, scope: str, batch: str, limit: int = 50000) -> list[dict]:
        return self.sample(scope, batch, limit)

    def delete_scope(self, prefix: str) -> int:
        if self.url:
            return self._col().delete_many({"scope": {"$regex": "^" + prefix.replace("|", "\\|")}}).deleted_count
        from ..plantdb import write
        try:
            self._ensure_sql()
            write("DELETE FROM qi_app.raw_records WHERE scope LIKE :p", {"p": prefix + "%"})
        except Exception:
            pass
        return 0


store = RawStore()
