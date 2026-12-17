"""VERITAS public website, as one module.

- web/index.html : the whole site (3D plants, workflows, Beyond-LLM scenes, tabs, chat UI)
- nucleus.py     : Nucleus, the site assistant (POST /api/nucleus)
- sapchat.py     : Ask SAP, plain-English questions over a simulated steel plant's SAP + MES (GET/POST /api/sapchat)

Plug it into any FastAPI app with ``veritas_site.mount(app)``. The host app decides sign-in; these paths are meant to be public.
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from .nucleus import router as nucleus_router
from .sapchat import router as sapchat_router

WEB = Path(__file__).resolve().parent / "web"
PUBLIC_PATHS = ("/veritas", "/api/nucleus", "/api/sapchat")


def mount(app: FastAPI, prefix: str = "/veritas") -> None:
    app.include_router(nucleus_router)
    app.include_router(sapchat_router)

    @app.get(prefix, include_in_schema=False)
    def _veritas_root():
        return RedirectResponse(prefix + "/")

    app.mount(prefix, StaticFiles(directory=WEB, html=True), name="veritas")
