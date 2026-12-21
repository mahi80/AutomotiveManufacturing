"""Who is in a workspace, what each person may do, and a log of what they did.

Membership: the first person from an organisation to sign in becomes its admin (with the three sign-off roles); later
colleagues from the same domain join as members. An admin names the workspace, invites people by address (from any
domain, which also lets them sign in), and sets their roles. An invitation wins over the address's domain.

Roles: admin (manages the team and can clear the workspace), quality, design, manufacturing (each signs off as itself),
member (works with data, signs nothing), viewer (reads only). Sign-offs carry the signer's typed name, a reason and a
hash chained to the workspace's previous sign-off, so a changed or removed sign-off shows.

Activity: every change through the API (and every download of evidence, files or pulled data) is logged with who,
what, when and the result; admins see it.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import pg, read, tenant, write

router = APIRouter()
ROLES = ["admin", "quality", "design", "manufacturing", "member", "viewer"]
SIGN = {"Design": "design", "Quality": "quality", "Manufacturing": "manufacturing"}
_cache: dict = {}


def ensure() -> None:
    ts = "TIMESTAMP" if pg() else "TEXT"
    write(f"CREATE TABLE IF NOT EXISTS qi_app.workspaces (id TEXT, name TEXT, created_at {ts})", {})
    write(f"CREATE TABLE IF NOT EXISTS qi_app.members (workspace TEXT, email TEXT, roles TEXT, invited_by TEXT, at {ts})", {})
    write(f"CREATE TABLE IF NOT EXISTS qi_app.activity (workspace TEXT, email TEXT, method TEXT, path TEXT, status INTEGER, at {ts})", {})


def _now():
    n = datetime.utcnow().replace(microsecond=0)
    return n if pg() else n.isoformat()


def _rows(sql: str, params: dict, limit: int = 500) -> list[dict]:
    try:
        return read(sql, params, limit)[1]
    except Exception:
        return []


def membership(email: str | None) -> dict | None:
    """The member row for an address (workspace and roles), cached for a few seconds."""
    if not email:
        return None
    email = email.lower()
    hit = _cache.get(email)
    if hit and time.time() - hit[0] < 10:
        return hit[1]
    rows = _rows("SELECT workspace, email, roles FROM qi_app.members WHERE email = :e", {"e": email}, 1)
    row = {"workspace": rows[0]["workspace"], "roles": set(json.loads(rows[0]["roles"] or "[]"))} if rows else None
    _cache[email] = (time.time(), row)
    return row


def invited(email: str) -> bool:
    return membership(email) is not None


def roles_of(email: str | None) -> set[str]:
    """Roles of the signed-in user in the current workspace. Without sign-in (local development) everything is allowed."""
    if not email:
        return set(ROLES)
    m = membership(email)
    return m["roles"] if m and m["workspace"] == tenant() else {"member"}


def on_sign_in(email: str) -> None:
    """First person from a workspace becomes its admin; later colleagues join as members."""
    from . import tenant_for
    ensure()
    email = email.lower()
    if invited(email):
        return
    ws = tenant_for(email)
    first = not _rows("SELECT email FROM qi_app.members WHERE workspace = :w", {"w": ws}, 1)
    roles = ["admin", "quality", "design", "manufacturing"] if first else ["member"]
    write("INSERT INTO qi_app.members VALUES (:w, :e, :r, :b, :t)", {"w": ws, "e": email, "r": json.dumps(roles), "b": "sign-in", "t": _now()})
    _cache.pop(email, None)


def workspace_name(ws: str) -> str:
    rows = _rows("SELECT name FROM qi_app.workspaces WHERE id = :w", {"w": ws}, 1)
    return rows[0]["name"] if rows else ws


def log(email: str | None, method: str, path: str, status: int) -> None:
    try:
        write("INSERT INTO qi_app.activity VALUES (:w, :e, :m, :p, :s, :t)", {"w": tenant(), "e": email or "demo", "m": method, "p": path[:300], "s": status, "t": _now()})
    except Exception:
        pass


# what a viewer may still do with POST (reads that use POST)
READ_POSTS = re.compile(r"^/api/(nucleus|sapchat|insight/event|lead/new|triage|askco|askco/upload|askco/sample|plant/[^/]+/(investigate|eng/search|eng/bom/diff|eng/wastage/check|eng/drawings/[^/]+/measure|map/suggest|connectors/[^/]+/preview|connectors/test)|connector-types)$")
ADMIN_ONLY = re.compile(r"^/api/(team(/.*)?|workspace/reset)$")
LOGGED_GETS = re.compile(r"/(audit/pack|audit/report|uploads/[^/]+/file|raw/[^/]+|connectors/[^/]+/client-cert)$")


class Guard:
    """ASGI middleware: refuses changes a user's role does not allow, and logs changes and downloads."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, sc, receive, send):
        path, method = sc.get("path", ""), sc.get("method", "GET")
        if sc["type"] != "http" or not path.startswith("/api/"):
            return await self.app(sc, receive, send)
        email = ((sc.get("session") or {}).get("user") or {}).get("email")
        roles = roles_of(email)
        change = method != "GET" and not READ_POSTS.match(path)
        if change and ADMIN_ONLY.match(path) and "admin" not in roles and not (path == "/api/team" and method == "GET"):
            log(email, method, path, 403)
            return await _deny(send, "Only the workspace admin can do this.")
        if change and roles <= {"viewer"}:
            log(email, method, path, 403)
            return await _deny(send, "Your role is viewer: you can look, not change. Ask your workspace admin for a member role.")
        status = {"code": 0}

        async def capture(msg):
            if msg["type"] == "http.response.start":
                status["code"] = msg["status"]
            await send(msg)
        await self.app(sc, receive, capture)
        if change or LOGGED_GETS.search(path):
            log(email, method, path, status["code"])


async def _deny(send, msg: str):
    body = json.dumps({"detail": msg}).encode()
    await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": body})


def can_sign(email: str | None, role: str) -> bool:
    return SIGN.get(role, "") in roles_of(email)


def chain(item: str, record: dict) -> str:
    """Hash of this sign-off chained to the workspace's previous one."""
    prev = _rows("SELECT note FROM qi_app.eng_approvals WHERE plant LIKE :w ORDER BY at DESC", {"w": tenant() + "|%"}, 1)
    p = ""
    if prev:
        try:
            p = json.loads(prev[0]["note"] or "{}").get("hash", "")
        except ValueError:
            p = ""
    return hashlib.sha256((p + json.dumps({"item": item, **record}, sort_keys=True)).encode()).hexdigest()


# ------------------------------------------------------------------ endpoints

def _email(request: Request) -> str | None:
    return ((request.session.get("user") or {}).get("email")) if "session" in request.scope else None


@router.get("/api/team")
def team(request: Request):
    ensure()
    me = _email(request)
    roles = roles_of(me)
    ws = tenant()
    out = {"workspace": ws, "name": workspace_name(ws), "me": {"email": me, "roles": sorted(roles)}, "roles": ROLES}
    members = _rows("SELECT email, roles, invited_by, at FROM qi_app.members WHERE workspace = :w ORDER BY at", {"w": ws})
    out["members"] = [{"email": m["email"], "roles": json.loads(m["roles"] or "[]"), "invited_by": m["invited_by"], "since": str(m["at"])[:10]} for m in members]
    if "admin" in roles:
        out["activity"] = [{**a, "at": str(a["at"])[:19].replace("T", " ")} for a in
                           _rows("SELECT email, method, path, status, at FROM qi_app.activity WHERE workspace = :w ORDER BY at DESC", {"w": ws}, 150)]
    return out


class Name(BaseModel):
    name: str = Field(min_length=2, max_length=60)


@router.post("/api/team/name")
def rename(body: Name):
    ensure()
    write("DELETE FROM qi_app.workspaces WHERE id = :w", {"w": tenant()})
    write("INSERT INTO qi_app.workspaces VALUES (:w, :n, :t)", {"w": tenant(), "n": body.name.strip(), "t": _now()})
    return {"ok": True, "name": body.name.strip()}


class Member(BaseModel):
    email: str = Field(max_length=200)
    roles: list[str] = ["member"]


def _clean(body: Member) -> tuple[str, list[str]]:
    e = body.email.strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", e):
        raise HTTPException(400, "Enter an email address.")
    roles = [r for r in ROLES if r in body.roles] or ["member"]
    return e, roles


def _admins(ws: str) -> list[str]:
    return [m["email"] for m in _rows("SELECT email, roles FROM qi_app.members WHERE workspace = :w", {"w": ws}) if "admin" in json.loads(m["roles"] or "[]")]


@router.post("/api/team/invite")
def invite(body: Member, request: Request):
    ensure()
    e, roles = _clean(body)
    m = membership(e)
    if m and m["workspace"] != tenant():
        raise HTTPException(409, "That address already belongs to another organisation's workspace.")
    write("DELETE FROM qi_app.members WHERE email = :e", {"e": e})
    write("INSERT INTO qi_app.members VALUES (:w, :e, :r, :b, :t)", {"w": tenant(), "e": e, "r": json.dumps(roles), "b": _email(request) or "demo", "t": _now()})
    _cache.pop(e, None)
    base = str(request.base_url).rstrip("/")
    return {"ok": True, "email": e, "roles": roles, "link": f"{base}/login",
            "note": "They sign in with Google or Microsoft using this address. Share the link with them."}


@router.post("/api/team/member")
def set_roles(body: Member):
    ensure()
    e, roles = _clean(body)
    m = membership(e)
    if not m or m["workspace"] != tenant():
        raise HTTPException(404, "not a member of this workspace")
    if "admin" not in roles and _admins(tenant()) == [e]:
        raise HTTPException(400, "The workspace needs at least one admin.")
    write("UPDATE qi_app.members SET roles = :r WHERE email = :e AND workspace = :w", {"r": json.dumps(roles), "e": e, "w": tenant()})
    _cache.pop(e, None)
    return {"ok": True}


@router.delete("/api/team/member")
def remove(email: str):
    ensure()
    e = email.strip().lower()
    if _admins(tenant()) == [e]:
        raise HTTPException(400, "The workspace needs at least one admin.")
    write("DELETE FROM qi_app.members WHERE email = :e AND workspace = :w", {"e": e, "w": tenant()})
    _cache.pop(e, None)
    return {"ok": True}
