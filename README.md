# AI quality investigation for manufacturers

When a customer complaint or a field failure comes in, this tool finds why, proves it with the plant's own records,
works out which batches are affected and where they went, and drafts the corrective action for an engineer to approve.

[![Watch the 2-minute demo with voice-over](twin/web/public/thumbs/demo-poster.jpg)](twin/web/public/media/demo.mp4)

*2 minutes, with voice-over: what the tool does for a plant. Turn the sound on. [Open the video file](twin/web/public/media/demo.mp4).
Live site: https://quality-investigation.onrender.com (sign-in required). Every plant, record and number shown is simulated; no customer data is used.*

![Status: pre-launch](https://img.shields.io/badge/status-pre--launch-f59e0b) ![Backend: FastAPI](https://img.shields.io/badge/backend-FastAPI-059669) ![Twin: Next.js and Three.js](https://img.shields.io/badge/twin-Next.js%20%2B%20Three.js-111827) ![Data: simulated](https://img.shields.io/badge/data-simulated-64748b)

## What it does

| Capability | What happens |
|---|---|
| **Live AI investigation** | Starting from the complaint alone, the AI pulls genealogy, machine tag history, lab results, alarms and deliveries; tests competing causes; finds the root cause; lists every affected batch and who has it. Rule-based run when no model key is set |
| **Seven plants in 3D** | Car, tractor and backhoe-loader assembly (20–21 stations each), steel, injection moulding, fasteners and pharma tablets. Each hides one fault and scores any investigation of it |
| **Engineering (PLM) layer** | ECO impact with a change-point test against the batches, BOM compare (is / is-not), BOM material wastage against the drawing's GD&T and actual goods receipts, drawing checks, cited engineering search, assembly instructions with a validator, design-review release gate |
| **Uploads and audit evidence** | Warranty claims, CAPA and 8D reports, handwritten notes, camera frames and drawings, read by a vision model; IATF 16949 and ISO 9001 clause checks, an 8D drafted from records, and a zipped evidence pack with SHA-256 manifest |
| **Connections** | SAP, Ignition, MES, LIMS, ServiceNow (OAuth) and line cameras per workstation. Shown with simulated data; no live plant system is connected |
| **ROI and pilot** | ROI calculator per plant type, a 4-week pilot plan, and an infrastructure table per cloud (Azure, AWS) |

## Where the code is

| Folder | What it holds |
|---|---|
| [`investigation/`](investigation/) | FastAPI backend: plant database (one schema per plant, PostgreSQL or SQLite), live investigation, engineering tools, uploads and audit, sign-in (Google, Microsoft). See [DEPLOY.md](investigation/DEPLOY.md) and [architecture](investigation/docs/architecture.md) |
| [`twin/`](twin/) | 3D twin web app (`twin/web`), plant simulators (`twin/sim`) and the video tooling (`twin/video`) |
| [`intake/`](intake/) | Reads a plant's quality files as they come (Excel, Word, PDF, scans) into standard records |
| [`qms-kit/`](qms-kit/) | IATF 16949, ISO 9001 and ISO 14001 documentation kit with Excel formats |
| [`environments/`](environments/) | The fastener and tablet plants as tasks for testing AI agents, with a scorer that resists shortcuts |
| [`graph/`](graph/) | ISA-95 plant model in RDF, SHACL data-quality gate and SPARQL tracing |
| [`research/`](research/) | Standards and record types by industry |

## Run it locally

```bash
cd investigation && pip install -e ".[web]" && AUTH_MODE=off uvicorn qinv.web.app:app --port 8000 --app-dir src   # http://localhost:8000
```

Without `PLANT_DB_URL` the plant tables are built in SQLite; without `ANTHROPIC_API_KEY` the investigation and document reading run rule-based.

## Run the twin

```bash
cd twin/web && npm install && npm run dev      # http://localhost:3000
```

The simulator, its API and the camera feed are optional. See [twin/README.md](twin/README.md).

## Run the intake pipeline

```bash
cd intake && pip install -r requirements.txt && python -m intake demo --serve      # http://127.0.0.1:8000
```

This reads the test files of two demo plants into memory and opens the review page. See [intake/README.md](intake/README.md).

## Run the environment

```bash
cd environments && python -m assay_env brief --plant tablets --task 8 && python -m assay_env gate
```

The first command shows what an agent is told and the tools it has, here for an out-of-specification result in the tablet plant. The second runs the reference solvers and the cheats over all 660 tasks of both plants. Nothing to install. See [environments/README.md](environments/README.md).

## Run the plant graph

```bash
cd graph && pip install -r requirements.txt
python -m assay_graph check --plant tablets --task 8 && python -m assay_graph contain --plant tablets --task 8
```

The first command builds the graph of the same tablet investigation, runs the data-quality gate over it and lists the records that break one of the plant's rules. The second lists the batches that went through the granulator while its timer card was faulty, and where each one is now. See [graph/README.md](graph/README.md).

## Status

| Piece | State |
|---|---|
| Backend, plant database, live investigation, engineering tools, uploads and audit | Working on simulated data; deployed on Render with PostgreSQL |
| 3D twin, seven plants | Working, with simplified machine models |
| SAP, Ignition, MES, ServiceNow, cameras | Designed and shown with simulated data; not connected to a live system |
| Customer data | None. No plant has supplied records yet |

## Research library

Standards, record types and plant clusters by industry: [automotive](research/automotive.md), [discrete assembly](research/discrete-assembly.md),
[components](research/components.md), [process industries](research/process-industries.md), [high-tech](research/high-tech.md),
[cross-cutting, including PLM and engineering change](research/cross-cutting.md).
