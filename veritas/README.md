# VERITAS website

The public VERITAS site as one module: the page, its assistant Nucleus, and the Ask SAP steel-plant demo.

| Path | What it is |
|---|---|
| `veritas_site/web/index.html` | The whole site: 3D plant popups, workflow viewer with engineering drawings, Beyond-LLM scenes, chapter 02 tabs (Workflows, Beyond LLM, Stack, How it fits, Audit & compliance, Proof), the Nucleus chat |
| `veritas_site/nucleus.py` | Nucleus, the site assistant. `POST /api/nucleus`. Calls Claude with `ANTHROPIC_API_KEY`; rate-limited per visitor and per day |
| `veritas_site/sapchat.py` | Ask SAP. `GET/POST /api/sapchat`. Plain-English questions over a simulated stainless-steel plant's SAP (PP, MM, QM, SD, PM, CO) and MES data, built into in-memory SQLite. Works without a key (keyword match, plain summary); with a key, Claude picks the query and writes the answer |
| `veritas_site/askco.py` | Ask your company. `POST /api/askco/upload` (raw .xlsx body, 2 MB max), `POST /api/askco/sample`, `POST /api/askco`. Each sheet becomes a table in a private in-memory SQLite database, gone 30 minutes after last use. Claude writes one SELECT, the database refuses anything but reads, one repair on error, then Claude answers from the rows |
| `veritas_site/insight.py` | Anonymous visitor signals. `POST /api/insight/event` (public, rate-limited): views, dead and repeated clicks, back-and-forth scrolling, long pauses, selected words, exit intent, questions and unanswered questions. `GET /api/insight` gives the team a summary of where people get stuck (keep it behind sign-in) |
| `tests/` | Module tests |

## Use it

```python
from fastapi import FastAPI
import veritas_site

app = FastAPI()
veritas_site.mount(app)          # /veritas/, /api/nucleus, /api/sapchat
```

Run on its own: `pip install -e ".[test]"`, then `uvicorn dev:app` with a two-line `dev.py` as above, and open http://localhost:8000/veritas/.

In this repository the investigation app (`investigation/src/qinv/web/app.py`) mounts it and keeps these three paths outside sign-in.

## Ground rules

- Demo plants and Ask SAP data are simulated. Customer and supplier names are generic. No real client is named.
- Research models are labelled Prototype, Research or In development.
- Example values are labelled as examples.
- Visitor signals carry no cookies and no personal data; the page says so in its footer. On phones Nucleus shows no pop-ups.
