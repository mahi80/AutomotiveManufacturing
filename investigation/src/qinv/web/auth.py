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

OPEN_PATHS = ("/login", "/auth", "/logout", "/healthz", "/favicon.ico", "/static/")

# Microsoft sign-in (for Microsoft 365 companies such as aelumconsulting.com): only these Entra tenants.
# A tenant can only own a domain it has verified, so the tenant check is what makes the domain trustworthy.
MS_AUTHORIZE = "https://login.microsoftonline.com/organizations/oauth2/v2.0/authorize"
MS_TOKEN = "https://login.microsoftonline.com/organizations/oauth2/v2.0/token"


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
    microsoft = bool(os.environ.get("MS_CLIENT_ID") and os.environ.get("MS_CLIENT_SECRET"))
    if microsoft:
        oauth.register("microsoft", client_id=os.environ["MS_CLIENT_ID"], client_secret=os.environ["MS_CLIENT_SECRET"],
                       authorize_url=MS_AUTHORIZE, access_token_url=MS_TOKEN,
                       api_base_url="https://graph.microsoft.com/v1.0/", client_kwargs={"scope": "User.Read"})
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
        return HTMLResponse(LOGIN_PAGE.replace("{{MS}}", MS_BUTTON if microsoft else ""))

    @app.get("/login/google")
    async def login_google(request: Request):
        return await oauth.google.authorize_redirect(request, str(request.url_for("auth")))

    def finish(request: Request, email: str, name: str, ok: bool):
        if not ok:
            request.session.clear()
            return HTMLResponse(LOGIN_PAGE.replace("{{MS}}", "").replace(
                "<!--msg-->", f'<p class="err">{_esc(email or "This account")} is not approved for this prototype. '
                              f'Ask the owner to add it, or use another account.</p>'), status_code=403)
        request.session["user"] = {"email": email, "name": name}
        if on_login:
            on_login(email)
        return RedirectResponse(request.session.pop("next", "/") or "/")

    @app.get("/auth")
    async def auth(request: Request):
        token = await oauth.google.authorize_access_token(request)
        info = token.get("userinfo") or {}
        email = info.get("email", "")
        return finish(request, email, info.get("name", email), allowed(email, bool(info.get("email_verified"))))

    if microsoft:
        @app.get("/login/microsoft")
        async def login_microsoft(request: Request):
            return await oauth.microsoft.authorize_redirect(request, str(request.url_for("auth_microsoft")))

        @app.get("/auth/microsoft")
        async def auth_microsoft(request: Request):
            token = await oauth.microsoft.authorize_access_token(request)
            me = (await oauth.microsoft.get("me", token=token)).json()
            org = (await oauth.microsoft.get("organization", token=token)).json().get("value", [{}])[0]
            email = (me.get("mail") or me.get("userPrincipalName") or "").lower()
            tenant_ok = org.get("id") in _list("ALLOWED_MS_TENANTS")
            return finish(request, email, me.get("displayName", email), tenant_ok and allowed(email, True))

    @app.get("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/login")


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


MS_BUTTON = """<a class="btn ms" href="/login/microsoft"><svg viewBox="0 0 21 21" width="18" height="18"><path fill="#f25022" d="M1 1h9v9H1z"/><path fill="#7fba00" d="M11 1h9v9h-9z"/><path fill="#00a4ef" d="M1 11h9v9H1z"/><path fill="#ffb900" d="M11 11h9v9h-9z"/></svg>Sign in with Microsoft</a>"""

LOGIN_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sign in · Quality investigation</title><style>
*{box-sizing:border-box}html,body{margin:0;height:100%}
body{font:15px/1.5 Inter,ui-sans-serif,system-ui,sans-serif;color:#e2e8f0;background:#0a0f14;display:grid;place-items:center;overflow:hidden}
.bg{position:fixed;inset:-30px;background:url(/static/login-bg.jpg) center/cover;filter:blur(3px) brightness(.55) saturate(.9);transform:scale(1.04)}
.veil{position:fixed;inset:0;background:radial-gradient(ellipse at 70% 40%,rgba(10,15,20,.15),rgba(10,15,20,.85) 70%)}
.card{position:relative;width:min(440px,92vw);background:rgba(2,6,23,.86);border:1px solid #334155;border-left:3px solid #fbbf24;
 border-radius:14px;padding:30px 30px 26px;backdrop-filter:blur(8px);box-shadow:0 30px 80px rgba(0,0,0,.5)}
.eyebrow{font-size:11px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:#38bdf8}
h1{margin:6px 0 4px;font-size:26px;line-height:1.2;letter-spacing:-.02em;color:#f8fafc}
p{margin:0 0 20px;color:#94a3b8;font-size:14px}
.btn{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;margin-top:10px;padding:12px 16px;border-radius:8px;
 font-weight:600;font-size:15px;text-decoration:none;border:1px solid #475569;color:#f1f5f9;background:#0f172a;transition:border-color .15s}
.btn:hover{border-color:#94a3b8}.btn.g{background:#f8fafc;color:#0f172a;border-color:#f8fafc}
.btn:focus-visible{outline:2px solid #38bdf8;outline-offset:2px}
.foot{margin-top:18px;font-size:12px;color:#64748b}.err{color:#fca5a5;background:rgba(127,29,29,.35);border-radius:8px;padding:10px 12px}
.live{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:#94a3b8;margin-top:14px}
.dot{width:8px;height:8px;border-radius:50%;background:#34d399;box-shadow:0 0 0 0 rgba(52,211,153,.6);animation:p 2s infinite}
@keyframes p{70%{box-shadow:0 0 0 8px rgba(52,211,153,0)}100%{box-shadow:0 0 0 0 rgba(52,211,153,0)}}
@media (prefers-reduced-motion:reduce){.dot{animation:none}}
</style></head><body><div class="bg"></div><div class="veil"></div>
<main class="card"><div class="eyebrow">Digital twin · quality investigation</div>
<h1>Why did the part fail? Ask the plant.</h1>
<p>A 3D twin of a simulated fastener plant, fed by SAP-shaped records and Ignition tag history. Approved accounts only.</p>
<!--msg-->
<a class="btn g" href="/login/google"><svg viewBox="0 0 48 48" width="18" height="18"><path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9 3.6l6.7-6.7C35.6 2.5 30.2 0 24 0 14.6 0 6.6 5.4 2.6 13.3l7.8 6C12.3 13.7 17.7 9.5 24 9.5z"/><path fill="#4285F4" d="M46.1 24.6c0-1.6-.1-3.1-.4-4.6H24v9h12.4c-.5 2.9-2.2 5.4-4.6 7l7.4 5.8c4.3-4 6.9-9.9 6.9-17.2z"/><path fill="#FBBC05" d="M10.4 28.7c-.5-1.4-.8-3-.8-4.7s.3-3.2.8-4.7l-7.8-6C.9 16.6 0 20.2 0 24s.9 7.4 2.6 10.7l7.8-6z"/><path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.4-5.8c-2.1 1.4-4.8 2.3-8.5 2.3-6.3 0-11.7-4.2-13.6-10l-7.8 6C6.6 42.6 14.6 48 24 48z"/></svg>Sign in with Google</a>
{{MS}}
<div class="live"><span class="dot"></span>Simulated plant · nothing here is a real company's data</div>
<div class="foot">Google for Gmail and Google Workspace accounts. Microsoft for Microsoft 365 work accounts.</div>
</main></body></html>"""
