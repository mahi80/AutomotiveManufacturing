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

OPEN_PATHS = ("/login", "/auth", "/logout", "/healthz", "/favicon.ico", "/static/", "/twin/media/", "/twin/thumbs/demo-poster.jpg")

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
<title>Sign in · Plant twins</title><style>
*{box-sizing:border-box}html,body{margin:0;height:100%}
body{font:15px/1.5 "IBM Plex Sans",Inter,ui-sans-serif,system-ui,sans-serif;color:#e9e7ff;background:#07050f;overflow-x:hidden}
/* aurora */
.aur{position:fixed;inset:-20%;filter:blur(80px);opacity:.55;pointer-events:none}
.aur i{position:absolute;border-radius:50%;mix-blend-mode:screen;animation:float 18s ease-in-out infinite alternate}
.aur i:nth-child(1){width:46vw;height:46vw;left:5%;top:5%;background:#7c3aed}
.aur i:nth-child(2){width:40vw;height:40vw;right:0;top:20%;background:#0ea5e9;animation-duration:22s}
.aur i:nth-child(3){width:34vw;height:34vw;left:35%;bottom:-5%;background:#f59e0b;opacity:.55;animation-duration:26s}
@keyframes float{to{transform:translate(6vw,-4vh) scale(1.15)}}
/* neon floor */
.floor{position:fixed;left:-50%;right:-50%;bottom:-10%;height:70vh;transform:perspective(600px) rotateX(64deg);transform-origin:50% 100%;
 background-image:linear-gradient(rgba(196,181,253,.8) 2px,transparent 2px),linear-gradient(90deg,rgba(125,211,252,.7) 2px,transparent 2px);
 background-size:70px 70px;animation:run 3.2s linear infinite;mask-image:linear-gradient(to top,#000 35%,transparent 95%)}
@keyframes run{to{background-position:0 70px}}
/* floating 3D plant cubes */
.cubes{position:fixed;inset:0;pointer-events:none;perspective:900px}
.pc{position:absolute;width:var(--s);height:var(--s);transform-style:preserve-3d;animation:bob 6s ease-in-out infinite alternate}
.cube{position:absolute;inset:0;transform-style:preserve-3d;animation:spin var(--d) linear infinite}
.cube b{position:absolute;inset:0;border:1.5px solid var(--c);background:color-mix(in srgb,var(--c) 22%,transparent);backdrop-filter:blur(2px);border-radius:10px;
 box-shadow:0 0 24px color-mix(in srgb,var(--c) 55%,transparent) inset}
.cube b:nth-child(1){transform:translateZ(calc(var(--s)/2))}.cube b:nth-child(2){transform:rotateY(180deg) translateZ(calc(var(--s)/2))}
.cube b:nth-child(3){transform:rotateY(90deg) translateZ(calc(var(--s)/2))}.cube b:nth-child(4){transform:rotateY(-90deg) translateZ(calc(var(--s)/2))}
.cube b:nth-child(5){transform:rotateX(90deg) translateZ(calc(var(--s)/2))}.cube b:nth-child(6){transform:rotateX(-90deg) translateZ(calc(var(--s)/2))}
.pc span{position:absolute;left:50%;top:calc(100% + 18px);transform:translateX(-50%);white-space:nowrap;font-size:12px;font-weight:600;color:#fff;
 background:rgba(15,10,30,.7);border:1px solid var(--c);padding:2px 9px;border-radius:999px}
@keyframes spin{to{transform:rotateX(-18deg) rotateY(360deg)}}@keyframes bob{to{translate:0 -18px}}
/* layout */
.wrap{position:relative;z-index:2;min-height:100%;display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:34px;padding:28px 24px}
.vid{width:min(640px,92vw);transform:perspective(1400px) rotateY(-7deg);transform-origin:left center}
.vid .frame{position:relative;border-radius:22px;padding:8px;background:rgba(18,12,38,.62);backdrop-filter:blur(14px);box-shadow:0 40px 90px -20px rgba(0,0,0,.75),0 0 0 1px rgba(255,255,255,.08) inset}
.vid video{display:block;width:100%;aspect-ratio:16/9;border-radius:15px;background:#000}
.vid h2{margin:0 0 10px;font-size:15px;font-weight:700;color:#fff;display:flex;align-items:center;gap:8px}
.vid h2 i{font-style:normal;font-size:11px;font-weight:700;color:#0b0618;background:#fcd34d;padding:3px 8px;border-radius:999px}
.vid p{margin:10px 2px 0;font-size:12.5px;color:#b9b3d9}
@media (max-width:1180px){.vid{transform:none}}
.card3d{perspective:1200px}
.card{position:relative;width:min(470px,92vw);padding:34px 32px 26px;border-radius:26px;background:rgba(18,12,38,.62);backdrop-filter:blur(18px) saturate(1.3);
 box-shadow:0 40px 90px -20px rgba(0,0,0,.7),0 0 0 1px rgba(255,255,255,.06) inset;transform-style:preserve-3d;transition:transform .2s ease-out}
.card:before{content:"";position:absolute;inset:-1.5px;border-radius:27px;padding:1.5px;background:conic-gradient(from var(--a),#a78bfa,#38bdf8,#f59e0b,#f472b6,#a78bfa);
 -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;animation:ring 6s linear infinite;pointer-events:none}
@property --a{syntax:"<angle>";inherits:false;initial-value:0deg}@keyframes ring{to{--a:360deg}}
.top{display:flex;align-items:center;gap:14px;transform:translateZ(40px)}
.maya{flex:none;filter:drop-shadow(0 10px 20px rgba(124,58,237,.5))}
.bubble{position:relative;background:#fff;color:#1e1b4b;font-weight:600;font-size:14px;padding:9px 13px;border-radius:16px 16px 16px 4px;line-height:1.35}
.maya .lids{transform-box:fill-box;transform-origin:50% 0;transform:scaleY(0);animation:blink 4s infinite}
@keyframes blink{0%,92%,100%{transform:scaleY(0)}95%{transform:scaleY(1)}}
.maya .hand{transform-box:view-box;transform-origin:92px 112px;animation:wave 2.6s ease-in-out infinite}
@keyframes wave{0%,40%,100%{transform:rotate(0)}10%{transform:rotate(-16deg)}20%{transform:rotate(12deg)}30%{transform:rotate(-12deg)}}
h1{margin:22px 0 8px;font-size:clamp(30px,4.2vw,40px);line-height:1.02;letter-spacing:-.035em;font-weight:800;transform:translateZ(60px);
 background:linear-gradient(100deg,#fff 10%,#c4b5fd 45%,#7dd3fc 75%,#fcd34d);-webkit-background-clip:text;background-clip:text;color:transparent}
.sub{margin:0 0 16px;color:#b9b3d9;font-size:14.5px;transform:translateZ(30px)}
.stickers{display:flex;flex-wrap:wrap;gap:7px;margin:0 0 20px;transform:translateZ(50px)}
.st{font-size:12px;font-weight:700;padding:5px 10px;border-radius:999px;color:#0b0618;box-shadow:0 6px 14px -6px rgba(0,0,0,.6)}
.st:nth-child(1){background:#c4b5fd;rotate:-3deg}.st:nth-child(2){background:#7dd3fc;rotate:2deg}.st:nth-child(3){background:#fcd34d;rotate:-1.5deg}.st:nth-child(4){background:#86efac;rotate:3deg}
.btn{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;margin-top:10px;padding:14px 16px;border-radius:999px;font-weight:700;font-size:15.5px;
 text-decoration:none;border:1px solid rgba(255,255,255,.18);color:#f5f3ff;background:rgba(255,255,255,.06);transition:transform .15s,box-shadow .15s;transform:translateZ(70px)}
.btn:hover{transform:translateZ(70px) translateY(-2px);box-shadow:0 14px 30px -10px rgba(167,139,250,.8)}
.btn.g{background:#fff;color:#0b0618;border-color:#fff}
.btn:focus-visible{outline:3px solid #a78bfa;outline-offset:3px}
.foot{margin-top:14px;font-size:12px;color:#8b84ad;transform:translateZ(20px)}.err{color:#fecaca;background:rgba(190,18,60,.25);border:1px solid rgba(244,63,94,.5);border-radius:14px;padding:10px 12px}
form{margin:0}.or{display:flex;align-items:center;gap:10px;color:#8b84ad;font-size:12px;margin:16px 0 4px}
.or:before,.or:after{content:"";flex:1;height:1px;background:rgba(255,255,255,.14)}
input{width:100%;margin-top:10px;padding:13px 16px;border-radius:999px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.06);color:#fff;font:inherit}
input:focus{outline:3px solid #a78bfa;border-color:#a78bfa}button.btn{cursor:pointer;font-family:inherit}.sent{color:#ddd6fe;font-size:14px;margin:0 0 4px}
.live{display:inline-flex;align-items:center;gap:7px;font-size:12px;color:#b9b3d9;margin-top:16px}
.dot{width:8px;height:8px;border-radius:50%;background:#4ade80;box-shadow:0 0 12px #4ade80}
@media (max-width:1250px){.pc{display:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.card{transition:none}}
</style></head><body>
<div class="aur" aria-hidden="true"><i></i><i></i><i></i></div><div class="floor" aria-hidden="true"></div>
<div class="cubes" aria-hidden="true">
 <div class="pc" style="--s:74px;--c:#f59e0b;--d:16s;left:3%;top:5%"><div class="cube"><b></b><b></b><b></b><b></b><b></b><b></b></div><span>Stainless steel</span></div>
 <div class="pc" style="--s:58px;--c:#f472b6;--d:13s;left:4%;bottom:8%"><div class="cube"><b></b><b></b><b></b><b></b><b></b><b></b></div><span>Car assembly</span></div>
 <div class="pc" style="--s:66px;--c:#38bdf8;--d:18s;right:4%;top:5%"><div class="cube"><b></b><b></b><b></b><b></b><b></b><b></b></div><span>Fasteners</span></div>
 <div class="pc" style="--s:52px;--c:#a78bfa;--d:14s;right:3%;bottom:10%"><div class="cube"><b></b><b></b><b></b><b></b><b></b><b></b></div><span>Injection moulding</span></div>
 <div class="pc" style="--s:44px;--c:#4ade80;--d:12s;left:46%;bottom:2%"><div class="cube"><b></b><b></b><b></b><b></b><b></b><b></b></div><span>Tablets</span></div>
</div>
<div class="wrap"><div class="card3d"><main class="card" id="card">
<div class="top"><svg class="maya" viewBox="0 0 120 120" width="76" height="76" aria-hidden="true"><defs><linearGradient id="mbg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#c084fc"/><stop offset=".55" stop-color="#8b5cf6"/><stop offset="1" stop-color="#38bdf8"/></linearGradient><clipPath id="mcl"><circle cx="60" cy="60" r="58"/></clipPath></defs><circle cx="60" cy="60" r="58" fill="url(#mbg)"/><g clip-path="url(#mcl)"><path d="M30 62C26 30 46 16 62 17C82 18 96 33 92 64C91 80 88 92 84 100L36 100C32 90 30 76 30 62Z" fill="#2b1b17"/><path d="M22 120C24 98 40 90 60 90C80 90 96 98 98 120Z" fill="#6d28d9"/><path d="M53 78L53 90Q60 95 67 90L67 78Z" fill="#e2a97f"/><ellipse cx="60" cy="58" rx="23" ry="26" fill="#f2c29b"/><path d="M37 52C38 36 50 29 62 30C73 31 82 38 83 50C76 42 66 39 56 41C48 43 42 47 37 52Z" fill="#2b1b17"/><circle cx="37" cy="66" r="2.2" fill="#fbbf24"/><circle cx="83" cy="66" r="2.2" fill="#fbbf24"/><ellipse cx="50" cy="56" rx="4.2" ry="4.6" fill="#fff"/><circle cx="50.6" cy="56.6" r="2.7" fill="#3b2418"/><ellipse cx="70" cy="56" rx="4.2" ry="4.6" fill="#fff"/><circle cx="70.6" cy="56.6" r="2.7" fill="#3b2418"/><g class="lids"><rect x="45" y="50.6" width="10" height="11" rx="4" fill="#f2c29b"/><rect x="65" y="50.6" width="10" height="11" rx="4" fill="#f2c29b"/></g><circle cx="60" cy="47.5" r="1.3" fill="#be123c"/><path d="M60 58Q58 64 61 65" fill="none" stroke="#c98b66" stroke-width="1.4" stroke-linecap="round"/><circle cx="45" cy="66" r="4" fill="#f472b6" opacity=".3"/><circle cx="75" cy="66" r="4" fill="#f472b6" opacity=".3"/><path d="M51 69Q60 77 69 69" fill="none" stroke="#9f1239" stroke-width="2.2" stroke-linecap="round"/><g class="hand"><path d="M92 120L88 96" stroke="#7c3aed" stroke-width="9" stroke-linecap="round"/><g transform="translate(87 84)" fill="#f2c29b"><rect x="-6" y="-4" width="12" height="13" rx="5"/><rect x="-6" y="-13" width="3" height="11" rx="1.5"/><rect x="-2.4" y="-15" width="3" height="13" rx="1.5"/><rect x="1.2" y="-14" width="3" height="12" rx="1.5"/><rect x="4.6" y="-11" width="2.8" height="9" rx="1.4"/></g></g></g></svg><div class="bubble">hey 👋 I'm Maya. Sign in and I'll walk you through the plants.</div></div>
<h1>Find the cause before the customer does.</h1>
<p class="sub">3D twins of five plants on SAP + Ignition data, with an AI agent that traces every fault to its records.</p>
<div class="stickers"><span class="st">🏭 5 plant twins</span><span class="st">🔌 SAP · Ignition</span><span class="st">🤖 AI investigator</span><span class="st">✅ human approves</span></div>
<!--msg-->
{{EMAIL_STEP}}
<a class="btn g" href="/login/google"><svg viewBox="0 0 48 48" width="18" height="18"><path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9 3.6l6.7-6.7C35.6 2.5 30.2 0 24 0 14.6 0 6.6 5.4 2.6 13.3l7.8 6C12.3 13.7 17.7 9.5 24 9.5z"/><path fill="#4285F4" d="M46.1 24.6c0-1.6-.1-3.1-.4-4.6H24v9h12.4c-.5 2.9-2.2 5.4-4.6 7l7.4 5.8c4.3-4 6.9-9.9 6.9-17.2z"/><path fill="#FBBC05" d="M10.4 28.7c-.5-1.4-.8-3-.8-4.7s.3-3.2.8-4.7l-7.8-6C.9 16.6 0 20.2 0 24s.9 7.4 2.6 10.7l7.8-6z"/><path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.4-5.8c-2.1 1.4-4.8 2.3-8.5 2.3-6.3 0-11.7-4.2-13.6-10l-7.8 6C6.6 42.6 14.6 48 24 48z"/></svg>Sign in with Google</a>
{{MS}}
<div class="live"><span class="dot"></span>Simulated plants · nothing here is a real company's data</div>
<div class="foot">{{FOOT}}</div>
</main></div>
<section class="vid" aria-label="Video: what the tool does">
 <h2>See what it does <i>1 min 40 s · voice-over</i></h2>
 <div class="frame"><video controls playsinline preload="metadata" poster="/twin/thumbs/demo-poster.jpg"><source src="/twin/media/demo.mp4" type="video/mp4">Your browser cannot play this video.</video></div>
 <p>A night-shift fault in a simulated steel plant, traced to its cause, the coils at risk and a ServiceNow problem, with SAP and Ignition data.</p>
</section></div>
<script>(function(){var c=document.getElementById("card");if(!c||matchMedia("(prefers-reduced-motion: reduce)").matches)return;
addEventListener("pointermove",function(e){var x=e.clientX/innerWidth-.5,y=e.clientY/innerHeight-.5;c.style.transform="rotateY("+(x*14)+"deg) rotateX("+(-y*12)+"deg)"});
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
<p class="foot"><a href="/login" style="color:#94a3b8">Use a different email</a></p>"""
        return LOGIN_PAGE.replace("{{EMAIL_STEP}}", step).split('<a class="btn g" href="/login/google">')[0] + "</main></div></div></body></html>"
    foot = ["Google for Gmail and Google Workspace accounts"]
    if microsoft:
        foot.append("Microsoft for Microsoft 365 work accounts")
    if email_enabled():
        foot.append("an emailed code for any approved work address")
    text = foot[0] + ("; " + "; ".join(foot[1:]) if len(foot) > 1 else "") + "."
    html = LOGIN_PAGE.replace("{{EMAIL_STEP}}", "").replace("{{MS}}", (MS_BUTTON if microsoft else "") + (EMAIL_FORM if email_enabled() else ""))
    return html.replace("{{FOOT}}", text)
