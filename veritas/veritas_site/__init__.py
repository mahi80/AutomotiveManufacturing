"""VERITAS public website, as one module.

- web/index.html : the whole site (3D plants, workflows, Beyond-LLM scenes, tabs, chat UI)
- nucleus.py     : Nucleus, the site assistant (POST /api/nucleus)
- insight.py     : anonymous visitor signals (POST /api/insight/event) and the team summary (GET /api/insight)
- leads.py       : pilot leads collected by Nucleus (POST /api/lead/new) and the team list (GET /api/leads)
- triage.py      : try your own complaint (POST /api/triage): hypotheses, checks and the data VERITAS would pull
- sapchat.py     : Ask SAP, plain-English questions over a simulated steel plant's SAP + MES (GET/POST /api/sapchat)
- askco.py       : Ask your company, upload an Excel (or use the sample company) and query it (POST /api/askco/upload, /api/askco/sample, /api/askco)

Plug it into any FastAPI app with ``veritas_site.mount(app)``. The host app decides sign-in; these paths are meant to be public.
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from .nucleus import router as nucleus_router
from .sapchat import router as sapchat_router
from .insight import router as insight_router
from .leads import router as leads_router
from .triage import router as triage_router
from .askco import router as askco_router

WEB = Path(__file__).resolve().parent / "web"
PUBLIC_PATHS = ("/veritas", "/api/nucleus", "/api/sapchat", "/api/insight/event", "/api/lead/new", "/api/triage", "/api/askco")   # GET /api/insight (the summary) and GET /api/leads stay behind the host app's sign-in


def mount(app: FastAPI, prefix: str = "/veritas") -> None:
    app.include_router(nucleus_router)
    app.include_router(sapchat_router)
    app.include_router(insight_router)
    app.include_router(leads_router)
    app.include_router(triage_router)
    app.include_router(askco_router)

    @app.get(prefix, include_in_schema=False)
    def _veritas_root():
        return RedirectResponse(prefix + "/")

    app.mount(prefix, StaticFiles(directory=WEB, html=True), name="veritas")
