"""Google sign-in for the whole site (investigation app and the 3D twin under /twin).

Who gets in: a verified Google account whose email domain is in ALLOWED_DOMAINS, or whose address
is in ALLOWED_EMAILS. Everyone else is refused after signing in. Both lists are plain environment
variables the owner edits on Render; secrets (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, SESSION_SECRET)
are set there by the owner and never live in this repository.
"""
from __future__ import annotations

import os

from authlib.integrations.starlette_client import OAuth
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware

OPEN_PATHS = ("/login", "/auth", "/logout", "/healthz", "/favicon.ico")


def _list(name: str) -> set[str]:
    return {x.strip().lower() for x in os.environ.get(name, "").split(",") if x.strip()}


def allowed(email: str, verified: bool) -> bool:
    email = (email or "").lower()
    if not verified or "@" not in email:
        return False
    return email in _list("ALLOWED_EMAILS") or email.rsplit("@", 1)[1] in _list("ALLOWED_DOMAINS")


def auth_enabled() -> bool:
    off = os.environ.get("AUTH_MODE", "google") == "off"
    if off and os.environ.get("RENDER"):          # never allow sign-in to be switched off on the hosted site
        raise RuntimeError("AUTH_MODE=off is only for local development")
    return not off


class RequireLogin(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith(OPEN_PATHS) or request.session.get("user"):
            return await call_next(request)
        # remember where to return after sign-in, but only for real page visits: the browser's own
        # favicon or asset requests must not overwrite it
        if request.method == "GET" and "text/html" in request.headers.get("accept", ""):
            request.session["next"] = str(request.url.path)
        return RedirectResponse("/login")


def install(app: FastAPI, page, on_login=None) -> None:
    if not auth_enabled():
        @app.get("/healthz")
        def health():
            return {"ok": True}
        return
    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "SESSION_SECRET"):
        if not os.environ.get(k):
            raise RuntimeError(f"{k} is not set")
    oauth = OAuth()
    oauth.register("google", client_id=os.environ["GOOGLE_CLIENT_ID"], client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
                   server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
                   client_kwargs={"scope": "openid email profile"})
    # order matters: sessions must wrap the login check
    app.add_middleware(RequireLogin)
    app.add_middleware(SessionMiddleware, secret_key=os.environ["SESSION_SECRET"], same_site="lax",
                       https_only=bool(os.environ.get("RENDER")), max_age=8 * 3600)

    @app.get("/healthz")
    def health():
        return {"ok": True}

    @app.get("/favicon.ico")
    def favicon():
        return Response(status_code=204)

    @app.get("/login", response_class=HTMLResponse)
    def login_page():
        return page.render(title="Sign in", body="""<div style="max-width:460px;margin:60px auto" class="card">
          <h1>Sign in</h1><p class="muted">This prototype is open to approved Google accounts only.</p>
          <a href="/login/google"><button class="primary">Sign in with Google</button></a></div>""")

    @app.get("/login/google")
    async def login_google(request: Request):
        return await oauth.google.authorize_redirect(request, str(request.url_for("auth")))

    @app.get("/auth")
    async def auth(request: Request):
        token = await oauth.google.authorize_access_token(request)
        info = token.get("userinfo") or {}
        email = info.get("email", "")
        if not allowed(email, bool(info.get("email_verified"))):
            request.session.clear()
            return HTMLResponse(page.render(title="Not approved", body=f"""<div style="max-width:520px;margin:60px auto" class="card">
              <h1>Not approved yet</h1><p>{_esc(email)} is not on the list for this prototype.
              Ask the owner to add it.</p><a href="/logout">Use another account</a></div>"""), status_code=403)
        request.session["user"] = {"email": email, "name": info.get("name", email)}
        if on_login:
            on_login(email)
        return RedirectResponse(request.session.pop("next", "/") or "/")

    @app.get("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/login")


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
