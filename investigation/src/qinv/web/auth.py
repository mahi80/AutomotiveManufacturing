"""Google sign-in for the whole site (investigation app and the 3D twin under /twin).

Who gets in: a verified Google account whose email domain is in ALLOWED_DOMAINS, or whose address
is in ALLOWED_EMAILS. Everyone else is refused after signing in. Both lists are plain environment
variables the owner edits on Render; secrets (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, SESSION_SECRET)
are set there by the owner and never live in this repository.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time

import httpx
from authlib.integrations.starlette_client import OAuth
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware

OPEN_PATHS = ("/login", "/auth", "/logout", "/healthz", "/favicon.ico", "/static/")

# Microsoft sign-in (for Microsoft 365 companies such as aelumconsulting.com): only these Entra tenants.
# A tenant can only own a domain it has verified, so the tenant check is what makes the domain trustworthy.
AELUM_TENANT = "f9149b8c-1d95-4ecf-b57b-ae01fbdaabdc"  # aelumconsulting.com, used when ALLOWED_MS_TENANTS is not set
MS_AUTHORIZE = "https://login.microsoftonline.com/organizations/oauth2/v2.0/authorize"
MS_TOKEN = "https://login.microsoftonline.com/organizations/oauth2/v2.0/token"


def _list(name: str) -> set[str]:
    return {x.strip().lower() for x in os.environ.get(name, "").split(",") if x.strip()}


def _domains() -> set[str]:
    # Any personal Gmail account may sign in unless ALLOW_GMAIL=0 is set on the host.
    extra = {"gmail.com", "googlemail.com"} if os.environ.get("ALLOW_GMAIL", "1") != "0" else set()
    return _list("ALLOWED_DOMAINS") | extra


def allowed(email: str, verified: bool) -> bool:
    email = (email or "").lower()
    if not verified or "@" not in email:
        return False
    return email in _list("ALLOWED_EMAILS") or email.rsplit("@", 1)[1] in _domains()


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


# ---- email one-time code (works for any company's email, no Google or Microsoft account needed) ----
CODE_TTL, MAX_TRIES, MAX_SENDS, SEND_WINDOW = 600, 5, 3, 900
_codes: dict[str, dict] = {}      # email -> {hash, expires, tries}; one instance on Render, so memory is enough
_sends: dict[str, list[float]] = {}


def email_enabled() -> bool:
    return bool(os.environ.get("RESEND_API_KEY") and os.environ.get("MAIL_FROM"))


def _hash(email: str, code: str) -> str:
    return hmac.new(os.environ["SESSION_SECRET"].encode(), f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


def send_code(email: str) -> None:
    """Sends a 6-digit code to an approved address. Silent for others, so the page never reveals who is approved."""
    now = time.time()
    recent = [t for t in _sends.get(email, []) if now - t < SEND_WINDOW]
    if not allowed(email, True) or len(recent) >= MAX_SENDS:
        return
    code = f"{secrets.randbelow(10**6):06d}"
    _codes[email] = {"hash": _hash(email, code), "expires": now + CODE_TTL, "tries": 0}
    _sends[email] = recent + [now]
    httpx.post("https://api.resend.com/emails", timeout=15,
               headers={"Authorization": f"Bearer {os.environ['RESEND_API_KEY']}"},
               json={"from": os.environ["MAIL_FROM"], "to": [email], "subject": f"{code} is your sign-in code",
                     "text": f"Your sign-in code for the quality investigation prototype is {code}.\n"
                             f"It expires in 10 minutes. If you did not ask for it, ignore this email."}).raise_for_status()


def check_code(email: str, code: str) -> bool:
    rec = _codes.get(email)
    if not rec or time.time() > rec["expires"] or rec["tries"] >= MAX_TRIES:
        _codes.pop(email, None)
        return False
    rec["tries"] += 1
    if hmac.compare_digest(rec["hash"], _hash(email, code.strip())):
        _codes.pop(email, None)
        return True
    return False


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
        return HTMLResponse(login_html(microsoft))

    @app.get("/login/google")
    async def login_google(request: Request):
        return await oauth.google.authorize_redirect(request, str(request.url_for("auth")))

    def finish(request: Request, email: str, name: str, ok: bool):
        if not ok:
            request.session.clear()
            return HTMLResponse(login_html(microsoft).replace(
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
            tenant_ok = org.get("id") in (_list("ALLOWED_MS_TENANTS") or {AELUM_TENANT})
            return finish(request, email, me.get("displayName", email), tenant_ok and allowed(email, True))

    if email_enabled():
        @app.post("/login/email")
        def login_email(request: Request, email: str = Form(...)):
            email = email.strip().lower()[:200]
            try:
                send_code(email)
            except httpx.HTTPError:
                return HTMLResponse(login_html(microsoft).replace("<!--msg-->", '<p class="err">The email could not be sent. Try again in a minute.</p>'), status_code=502)
            request.session["code_email"] = email
            return HTMLResponse(login_html(microsoft, step_email=email))

        @app.post("/login/email/verify")
        def verify_email(request: Request, code: str = Form(...)):
            email = request.session.get("code_email", "")
            if email and check_code(email, code):
                request.session.pop("code_email", None)
                return finish(request, email, email, True)
            return HTMLResponse(login_html(microsoft, step_email=email).replace(
                "<!--msg-->", '<p class="err">That code is wrong or has expired. Check the latest email, or start again.</p>'), status_code=401)

    @app.get("/auth/policy")
    def policy():
        # Which email domains may sign in (no individual addresses are shown).
        return {"domains": sorted(_domains()), "approved_addresses": len(_list("ALLOWED_EMAILS")),
                "google": True, "microsoft": microsoft, "email_code": bool(os.environ.get("RESEND_API_KEY"))}

    @app.get("/api/me")
    def me(request: Request):
        user = request.session.get("user") or {}
        return {"email": user.get("email"), "name": user.get("name")}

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
form{margin:0}.or{display:flex;align-items:center;gap:10px;color:#64748b;font-size:12px;margin:16px 0 4px}
.or:before,.or:after{content:"";flex:1;height:1px;background:#334155}
input{width:100%;margin-top:10px;padding:12px 14px;border-radius:8px;border:1px solid #475569;background:#0f172a;color:#f1f5f9;font:inherit}
input:focus{outline:2px solid #38bdf8;border-color:#38bdf8}button.btn{cursor:pointer;font-family:inherit}.sent{color:#cbd5e1;font-size:14px;margin:0 0 4px}
.live{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:#94a3b8;margin-top:14px}
.dot{width:8px;height:8px;border-radius:50%;background:#34d399;box-shadow:0 0 0 0 rgba(52,211,153,.6);animation:p 2s infinite}
@keyframes p{70%{box-shadow:0 0 0 8px rgba(52,211,153,0)}100%{box-shadow:0 0 0 0 rgba(52,211,153,0)}}
@media (prefers-reduced-motion:reduce){.dot{animation:none}}
</style></head><body><div class="bg"></div><div class="veil"></div>
<main class="card"><div class="eyebrow">Digital twin · quality investigation</div>
<h1>Why did the part fail? Ask the plant.</h1>
<p>A 3D twin of a simulated fastener plant, fed by SAP-shaped records and Ignition tag history. Approved accounts only.</p>
<!--msg-->
{{EMAIL_STEP}}
<a class="btn g" href="/login/google"><svg viewBox="0 0 48 48" width="18" height="18"><path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9 3.6l6.7-6.7C35.6 2.5 30.2 0 24 0 14.6 0 6.6 5.4 2.6 13.3l7.8 6C12.3 13.7 17.7 9.5 24 9.5z"/><path fill="#4285F4" d="M46.1 24.6c0-1.6-.1-3.1-.4-4.6H24v9h12.4c-.5 2.9-2.2 5.4-4.6 7l7.4 5.8c4.3-4 6.9-9.9 6.9-17.2z"/><path fill="#FBBC05" d="M10.4 28.7c-.5-1.4-.8-3-.8-4.7s.3-3.2.8-4.7l-7.8-6C.9 16.6 0 20.2 0 24s.9 7.4 2.6 10.7l7.8-6z"/><path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.4-5.8c-2.1 1.4-4.8 2.3-8.5 2.3-6.3 0-11.7-4.2-13.6-10l-7.8 6C6.6 42.6 14.6 48 24 48z"/></svg>Sign in with Google</a>
{{MS}}
<div class="live"><span class="dot"></span>Simulated plant · nothing here is a real company's data</div>
<div class="foot">{{FOOT}}</div>
</main></body></html>"""


EMAIL_FORM = """<div class="or">or with a code by email</div><form method="post" action="/login/email">
<input name="email" type="email" required autocomplete="email" placeholder="you@company.com" aria-label="Work email">
<button class="btn" type="submit">Email me a sign-in code</button></form>"""


def login_html(microsoft: bool, step_email: str | None = None) -> str:
    if step_email:
        step = f"""<p class="sent">If <b>{_esc(step_email)}</b> is approved, a 6-digit code is on its way. It expires in 10 minutes.</p>
<form method="post" action="/login/email/verify"><input name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{{6}}"
maxlength="6" required placeholder="6-digit code" aria-label="Sign-in code" autofocus><button class="btn g" type="submit">Sign in</button></form>
<p class="foot"><a href="/login" style="color:#94a3b8">Use a different email</a></p>"""
        return LOGIN_PAGE.replace("{{EMAIL_STEP}}", step).split('<a class="btn g" href="/login/google">')[0] + "</main></body></html>"
    foot = ["Google for Gmail and Google Workspace accounts"]
    if microsoft:
        foot.append("Microsoft for Microsoft 365 work accounts")
    if email_enabled():
        foot.append("an emailed code for any approved work address")
    text = foot[0] + ("; " + "; ".join(foot[1:]) if len(foot) > 1 else "") + "."
    html = LOGIN_PAGE.replace("{{EMAIL_STEP}}", "").replace("{{MS}}", (MS_BUTTON if microsoft else "") + (EMAIL_FORM if email_enabled() else ""))
    return html.replace("{{FOOT}}", text)
