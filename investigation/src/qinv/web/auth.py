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

OPEN_PATHS = ("/veritas", "/api/nucleus", "/api/sapchat", "/api/insight/event", "/api/lead/new", "/api/triage", "/api/askco", "/login", "/auth", "/logout", "/healthz", "/favicon.ico", "/static/", "/twin/media/", "/twin/thumbs/demo-poster.jpg")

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
    if email in _list("ALLOWED_EMAILS") or email.rsplit("@", 1)[1] in _domains():
        return True
    try:   # invited into a workspace by its admin
        from ..plantdb.team import invited
        return invited(email)
    except Exception:
        return False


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
            from ..plantdb.team import invited
            return finish(request, email, me.get("displayName", email), (tenant_ok or invited(email)) and allowed(email, True))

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
        from ..plantdb import tenant_for
        user = request.session.get("user") or {}
        from ..plantdb.team import roles_of, workspace_name
        ws = tenant_for(user.get("email")) if user else None
        return {"email": user.get("email"), "name": user.get("name"), "workspace": ws, "workspace_name": workspace_name(ws) if ws else None,
                "roles": sorted(roles_of(user.get("email"))) if user else []}

    @app.get("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/login")


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


MS_BUTTON = """<a class="btn ms" href="/login/microsoft"><svg viewBox="0 0 21 21" width="18" height="18"><path fill="#f25022" d="M1 1h9v9H1z"/><path fill="#7fba00" d="M11 1h9v9h-9z"/><path fill="#00a4ef" d="M1 11h9v9H1z"/><path fill="#ffb900" d="M11 11h9v9h-9z"/></svg>Sign in with Microsoft</a>"""

LOGIN_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sign in · VERITAS</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/inter-tight@5/index.css"><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/ibm-plex-mono@5/index.css">
<style>
*{box-sizing:border-box}html,body{margin:0;min-height:100%}
:root{--ink:#14171a;--ink2:#59616a;--ink3:#8a929a;--rule:#dde1e5;--amber:#f0a530;--sans:"Inter Tight",Inter,ui-sans-serif,system-ui,sans-serif;--mono:"IBM Plex Mono",ui-monospace,monospace}
body{font:15px/1.5 var(--sans);color:var(--ink);background:#f3f4f6;overflow-x:hidden}
/* light grid floor, like the site */
.floor{position:fixed;left:-50%;right:-50%;bottom:-12%;height:70vh;transform:perspective(700px) rotateX(64deg);transform-origin:50% 100%;pointer-events:none;
 background-image:linear-gradient(#d6dbe0 1.5px,transparent 1.5px),linear-gradient(90deg,#d6dbe0 1.5px,transparent 1.5px);background-size:72px 72px;
 animation:run 4s linear infinite;mask-image:linear-gradient(to top,#000 30%,transparent 92%)}
@keyframes run{to{background-position:0 72px}}
.glow{position:fixed;width:46vw;height:46vw;right:-10vw;top:-12vw;border-radius:50%;background:radial-gradient(circle,rgba(240,165,48,.22),transparent 65%);pointer-events:none}
.brand{position:fixed;top:22px;left:28px;display:flex;align-items:center;gap:10px;font:600 17px var(--sans);letter-spacing:.22em;color:var(--ink);text-decoration:none;z-index:3}
.wrap{position:relative;z-index:2;min-height:100vh;display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:40px;padding:84px 24px 40px}
.card3d{perspective:1200px}
.card{position:relative;width:min(460px,92vw);padding:32px 30px 24px;border-radius:24px;background:#fff;border:1px solid var(--rule);
 box-shadow:0 10px 0 #e3e7eb,0 40px 80px -30px rgba(20,23,26,.25);transform-style:preserve-3d;transition:transform .2s ease-out}
.top{display:flex;align-items:center;gap:14px;transform:translateZ(40px)}
.orb{flex:none;width:58px;height:58px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#3a4552,#0e1114 70%);position:relative;box-shadow:0 10px 24px rgba(20,23,26,.25)}
.orb:before{content:"";position:absolute;inset:16px;background:var(--amber);clip-path:polygon(50% 0,100% 38%,82% 100%,18% 100%,0 38%);animation:spin 6s linear infinite}
.orb:after{content:"";position:absolute;inset:-6px;border-radius:50%;border:1.5px solid rgba(20,23,26,.25);transform:rotateX(70deg) rotateZ(20deg)}
@keyframes spin{to{transform:rotate(360deg)}}
.bubble{background:#f3f5f7;border:1px solid var(--rule);color:var(--ink);font-size:14px;padding:9px 13px;border-radius:14px 14px 14px 4px;line-height:1.35}
.bubble small{display:block;font:500 10.5px var(--mono);color:#b9770e;letter-spacing:.04em}
h1{margin:22px 0 8px;font-size:clamp(30px,4vw,40px);line-height:1.02;letter-spacing:-.035em;font-weight:600;transform:translateZ(60px)}
.sub{margin:0 0 16px;color:var(--ink2);font-size:15px;transform:translateZ(30px)}
.stickers{display:flex;flex-wrap:wrap;gap:7px;margin:0 0 20px;transform:translateZ(50px)}
.st{font:500 12px var(--sans);padding:5px 11px;border-radius:999px;color:var(--ink);background:#f3f5f7;border:1px solid var(--rule)}
.btn{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;margin-top:12px;padding:13px 16px;border-radius:14px;font:600 15.5px var(--sans);
 text-decoration:none;color:var(--ink);border:1px solid #cfd5db;background:linear-gradient(180deg,#fff,#eef1f4);box-shadow:0 5px 0 #cfd5db;
 transition:transform .15s,box-shadow .15s;transform:translateZ(70px)}
.btn:hover{transform:translateZ(70px) translateY(-2px);box-shadow:0 7px 0 #cfd5db,0 14px 24px rgba(20,23,26,.08)}
.btn:active{transform:translateZ(70px) translateY(4px);box-shadow:0 1px 0 #cfd5db}
.btn.g{background:linear-gradient(180deg,#ffd27a,#f0a530);border-color:#e0951f;box-shadow:0 5px 0 #c47f12}
.btn.g:hover{box-shadow:0 7px 0 #c47f12,0 14px 26px rgba(240,165,48,.3)}.btn.g:active{box-shadow:0 1px 0 #c47f12}
.btn.g svg{background:#fff;border-radius:50%;padding:2px;width:22px;height:22px}
.btn:focus-visible{outline:2px solid var(--ink);outline-offset:3px}
.foot{margin-top:14px;font-size:12px;color:var(--ink3);transform:translateZ(20px)}
.err{color:#a3181f;background:#fff1f1;border:1px solid #e5484d;border-radius:12px;padding:10px 12px}
form{margin:0}.or{display:flex;align-items:center;gap:10px;color:var(--ink3);font:500 11.5px var(--mono);margin:18px 0 4px}
.or:before,.or:after{content:"";flex:1;height:1px;background:var(--rule)}
input{width:100%;margin-top:10px;padding:13px 16px;border-radius:14px;border:1px solid #cfd5db;background:#fbfbfc;color:var(--ink);font:inherit}
input:focus{outline:2px solid var(--amber);border-color:var(--amber)}button.btn{cursor:pointer}.sent{color:var(--ink2);font-size:14px;margin:0 0 4px}
.live{display:inline-flex;align-items:center;gap:7px;font:500 11.5px var(--mono);color:var(--ink2);margin-top:16px}
.dot{width:8px;height:8px;border-radius:50%;background:#1fbf6a;box-shadow:0 0 0 4px rgba(31,191,106,.15)}
.vid{width:min(640px,92vw)}
.vid h2{margin:0 0 10px;font-size:15px;font-weight:600;display:flex;align-items:center;gap:8px}
.vid h2 i{font:500 11.5px var(--mono);font-style:normal;color:var(--ink3)}
.vid .frame{border-radius:20px;padding:8px;background:#fff;border:1px solid var(--rule);box-shadow:0 10px 0 #e3e7eb,0 40px 80px -30px rgba(20,23,26,.25)}
.vid video{display:block;width:100%;aspect-ratio:16/9;border-radius:13px;background:#0e1114}
.vid p{margin:12px 2px 0;font-size:13px;color:var(--ink2)}
.vid a.site{display:inline-block;margin-top:10px;font:600 13px var(--sans);color:#8a5a06;background:#fff8ec;border:1px solid var(--amber);border-radius:999px;padding:6px 13px;text-decoration:none}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.card{transition:none}}
</style></head><body>
<div class="glow" aria-hidden="true"></div><div class="floor" aria-hidden="true"></div>
<a class="brand" href="/veritas/" aria-label="VERITAS website"><svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><path d="M2 3h5l4 12 4-12h5L13 20H9z" fill="currentColor"/><rect x="17" y="17" width="4" height="4" fill="#f0a530"/></svg>VERITAS</a>
<div class="wrap"><div class="card3d"><main class="card" id="card">
<div class="top"><div class="orb" aria-hidden="true"></div><div class="bubble"><small>NUCLEUS</small>Sign in and I'll walk you through the plants.</div></div>
<h1>Find the cause before the customer does.</h1>
<p class="sub">3D plant twins on SAP and Ignition data, with an AI investigator that traces every fault to its records. A person signs off.</p>
<div class="stickers"><span class="st">Plant twins</span><span class="st">SAP · Ignition</span><span class="st">AI investigator</span><span class="st">People approve</span></div>
<!--msg-->
{{EMAIL_STEP}}
<a class="btn g" href="/login/google"><svg viewBox="0 0 48 48" width="18" height="18"><path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9 3.6l6.7-6.7C35.6 2.5 30.2 0 24 0 14.6 0 6.6 5.4 2.6 13.3l7.8 6C12.3 13.7 17.7 9.5 24 9.5z"/><path fill="#4285F4" d="M46.1 24.6c0-1.6-.1-3.1-.4-4.6H24v9h12.4c-.5 2.9-2.2 5.4-4.6 7l7.4 5.8c4.3-4 6.9-9.9 6.9-17.2z"/><path fill="#FBBC05" d="M10.4 28.7c-.5-1.4-.8-3-.8-4.7s.3-3.2.8-4.7l-7.8-6C.9 16.6 0 20.2 0 24s.9 7.4 2.6 10.7l7.8-6z"/><path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.4-5.8c-2.1 1.4-4.8 2.3-8.5 2.3-6.3 0-11.7-4.2-13.6-10l-7.8 6C6.6 42.6 14.6 48 24 48z"/></svg>Sign in with Google</a>
{{MS}}
<div class="live"><span class="dot"></span>Simulated plants · nothing here is a real company's data</div>
<div class="foot">{{FOOT}}</div>
</main></div>
<section class="vid" aria-label="Video: what the tool does">
 <h2>See what it does <i>2 min · voice-over</i></h2>
 <div class="frame"><video controls playsinline preload="metadata" poster="/twin/thumbs/demo-poster.jpg"><source src="/twin/media/demo.mp4" type="video/mp4">Your browser cannot play this video.</video></div>
 <p>A night-shift fault in a simulated steel plant, traced to its cause, the coils at risk and a ServiceNow problem, with SAP and Ignition data.</p>
 <a class="site" href="/veritas/">See the VERITAS website, no sign-in needed</a>
</section></div>
<script>(function(){var c=document.getElementById("card");if(!c||matchMedia("(prefers-reduced-motion: reduce)").matches||!matchMedia("(pointer:fine)").matches)return;
addEventListener("pointermove",function(e){var x=e.clientX/innerWidth-.5,y=e.clientY/innerHeight-.5;c.style.transform="rotateY("+(x*10)+"deg) rotateX("+(-y*8)+"deg)"});
addEventListener("pointerleave",function(){c.style.transform=""})})();</script>
</body></html>"""


EMAIL_FORM = """<div class="or">or with a code by email</div><form method="post" action="/login/email">
<input name="email" type="email" required autocomplete="email" placeholder="you@company.com" aria-label="Work email">
<button class="btn" type="submit">Email me a sign-in code</button></form>"""


def login_html(microsoft: bool, step_email: str | None = None) -> str:
    if step_email:
        step = f"""<p class="sent">If <b>{_esc(step_email)}</b> is approved, a 6-digit code is on its way. It expires in 10 minutes.</p>
<form method="post" action="/login/email/verify"><input name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{{6}}"
maxlength="6" required placeholder="6-digit code" aria-label="Sign-in code" autofocus><button class="btn g" type="submit">Sign in</button></form>
<p class="foot"><a href="/login" style="color:#59616a">Use a different email</a></p>"""
        return LOGIN_PAGE.replace("{{EMAIL_STEP}}", step).split('<a class="btn g" href="/login/google">')[0] + "</main></div></div></body></html>"
    foot = ["Google for Gmail and Google Workspace accounts"]
    if microsoft:
        foot.append("Microsoft for Microsoft 365 work accounts")
    if email_enabled():
        foot.append("an emailed code for any approved work address")
    text = foot[0] + ("; " + "; ".join(foot[1:]) if len(foot) > 1 else "") + "."
    html = LOGIN_PAGE.replace("{{EMAIL_STEP}}", "").replace("{{MS}}", (MS_BUTTON if microsoft else "") + (EMAIL_FORM if email_enabled() else ""))
    return html.replace("{{FOOT}}", text)
