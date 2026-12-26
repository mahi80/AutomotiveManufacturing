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
| **Live AI investigation** | Starting from the complaint alone, the AI pulls genealogy, machine tag history, lab results, alarms, engineering changes and deliveries; tests competing causes; finds the root cause; lists every affected batch and who has it. Rule-based run when no model key is set |
| **Your plant, your line** | A client builds its own plant from the car, tractor or backhoe line: rename, remove, reorder or add machines (5–40), with measured parameters and limits. The 3D twin, synthetic records and the investigation follow that line |
| **Seven demo plants in 3D** | Car, tractor and backhoe-loader assembly, steel, injection moulding, fasteners and pharma tablets. Each hides one fault and scores any investigation of it |
| **Real connectors** | ServiceNow, SAP / OData (S/4HANA, SAP sandbox), SQL databases (MES, historian), OPC UA (Ignition, Kepware) and REST APIs: test, browse, preview, pull. Credentials encrypted; private addresses refused. Pulled rows kept as received in a schemaless store (MongoDB with `MONGO_URL`, else PostgreSQL JSONB) |
| **Mapping and syncs** | Pulled rows become the plant's own batches, station passes, machine readings, alarms, lab results, complaints and deliveries (batch found from the passes when a reading has none); syncs repeat it on a schedule, newer rows only |
| **Workspaces, team and roles** | Each organisation works in its own workspace. Admin names it, invites people (any domain) and sets roles: admin, quality / design / manufacturing sign-off, member, viewer. Sign-offs carry name, reason and a chained hash; every change and download is logged |
| **Engineering (PLM) layer** | ECO impact with a change-point test, BOM compare, BOM material wastage against the drawing's GD&T and actual receipts, drawing checks, cited engineering search, assembly instructions with a validator, design-review release gate; imports of the plant's own BOM, ECO list, control plan, specs and weights |
| **Uploads and audit evidence** | Warranty claims, CAPA and 8D reports, handwritten notes, camera frames and drawings, read by a vision model; IATF 16949 and ISO 9001 clause checks, an 8D drafted from records, and a zipped evidence pack with SHA-256 manifest |
| **ROI and pilot** | ROI calculator per plant type, a 4-week pilot plan, and an infrastructure table per cloud (Azure, AWS) |

## Universal HMI Intelligence Platform (proposed)

This repository is the first potential domain application for a broader **Human–Machine Interaction Intelligence (HMII)** platform: a governed intelligence layer for interactions across people, machines, software, robots, vehicles, AI agents and connected environments.

The proposed platform captures permissioned interaction events, resolves intent and context, coordinates approved workflows, verifies outcomes against source systems, and evaluates interaction quality. The target architecture, canonical event schema, privacy and safety principles, MVP, differentiation and business model are documented in [docs/universal-hmi-intelligence-platform.md](docs/universal-hmi-intelligence-platform.md).

**Status: strategy and target architecture only.** This is not an implemented universal HMI runtime. The existing application remains the manufacturing system of record; the proposal adds a future shared platform layer and a manufacturing adapter without changing the current read-only connector boundary, evidence ledger or engineer approvals.

## JEPA representation learning (planned)

A separate Rust + Candle research project is being planned to improve engineering drawing similarity, ECO impact candidate discovery, design-review evidence retrieval, and later inspection-image / plant-twin fault-case retrieval. JEPA will rank candidate representations; it will **not** replace OCR, CAD geometry, GD&T / tolerance checks, BOM effectivity, the evidence ledger, or engineer sign-off.

- Architecture, boundaries and delivery gates: [docs/jepa-integration.md](docs/jepa-integration.md)
- Standalone Rust model repository: [mahi80/Manufacturing_Jepa](https://github.com/mahi80/Manufacturing_Jepa)

**Status: planning only.** No JEPA model service endpoint, host adapter or production model call is implemented. The current research repository contains Python/PyTorch prototypes and a Rust/Candle migration scaffold; it does not yet provide a trained production JEPA model.

### Proposed integration boundary

- **This repository (host application):** owns plant connectors and credentials, intake/staging, semantic mapping, tenant/workspace identity, document ACLs, source-of-truth records, deterministic validation, evidence ledger, audit, approvals and user experience.
- **Manufacturing_Jepa (model service):** will own model training/inference, embeddings and candidate ranking. It receives only minimum, permission-checked normalized inputs and returns candidate references with provenance. It must not hold plant credentials, grant access or write to source systems.
- **Trust boundary:** this application must re-fetch each returned source record, re-check tenant/document permissions and run deterministic checks before adding it to the evidence ledger or presenting it as verified evidence.

### Integration delivery gates

| Workstream | Required outcome | Current status |
|---|---|---|
| Versioned service contract | Request/response schemas, task types, tenant/source references, revisions, payload limits, errors and timeout policy | **Not implemented** |
| Rust/Candle inference | Trained encoder/predictor, model loading/versioning and reproducible inference | **Research scaffold only** |
| Host data adapters | Normalize drawings, parts, BOMs, ECOs, quality records, inspection images and later time-series | **Not implemented** |
| Authorization | Tenant isolation and host-side ACL re-check for every returned candidate | **Existing host controls; JEPA end-to-end authorization tests pending** |
| Provenance | Source IDs, revision, page/region or time range, model version and ranking rationale | **Not implemented end to end** |
| Evaluation | Golden dataset, Recall@K/Precision@K/MRR, baseline comparison, false-positive analysis and latency budget | **Not implemented for JEPA integration** |
| Operations | Container deployment, health checks, model registry, tracing/monitoring, resource limits and rollback | **Not implemented** |
| Governance | Customer-IP protection, retention/deletion, audit and no cross-tenant training by default | **Requirements to be enforced and verified** |
| First vertical slice | Similar drawing/part retrieval or ECO candidate discovery through evidence-led engineer review | **Not implemented** |

**First integration milestone:** deliver one complete similar-drawing/part retrieval flow: host authorization and normalization → versioned JEPA request → ranked references with provenance → host re-fetch and ACL verification → deterministic checks → evidence ledger → engineer review. Acceptance must include tenant-isolation tests, golden-set retrieval metrics, latency/resource measurements, audit coverage and rollback documentation.

No JEPA endpoint, host adapter, production model call or write-back is claimed today. This is a target integration plan, not a deployed capability.

## Where the code is

| Folder | What it holds |
|---|---|
| [`investigation/`](investigation/) | FastAPI backend: plant database (one schema per plant, PostgreSQL or SQLite), live investigation, engineering tools, uploads and audit, sign-in (Google, Microsoft). See [DEPLOY.md](investigation/DEPLOY.md) and [architecture](investigation/docs/architecture.md) |
| [`twin/`](twin/) | 3D twin web app (`twin/web`), plant simulators (`twin/sim`) and the video tooling (`twin/video`) |
| [`intake/`](intake/) | Reads a plant's quality files as they come (Excel, Word, PDF, scans) into standard records |
| [`qms-kit/`](qms-kit/) | IATF 16949, ISO 9001 and ISO 14001 documentation kit with Excel formats |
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

For bulk quality files (Excel, Word, PDF, scans): reads them into standard records and opens a review page. See [intake/README.md](intake/README.md).

## Status

| Piece | State |
|---|---|
| Backend, plant database, live investigation, engineering tools, uploads and audit | Working; deployed on Render with PostgreSQL |
| Workspaces, team and roles, activity log | Working; workspace from the sign-in domain or an invitation |
| Plant builder | Working; synthetic records generated per line |
| Connectors, mapping and syncs | Working; tested against local stand-ins and a real OPC UA server. Not yet run against a client's live SAP, Ignition or ServiceNow |
| 3D twin | Working, with simplified machine models; a built plant's twin shows its synthetic run, not live readings yet |
| Customer data | None yet |

## To do

**Before the first client pilot**
- [ ] Set a separate `CONNECTOR_KEY` on Render (connector credentials are encrypted with it)
- [ ] Paid Render instance, so the site and the sync scheduler do not sleep
- [x] Client workspaces, plant builder, real connectors, mapping and syncs
- [x] Team, roles, named sign-offs and activity log
- [x] Saved investigation cases: list, owner, status, D1–D8 history, effectiveness check
- [x] Replay of the plant's closed cases, scored against what its engineers found (the pilot's success measure)
- [ ] Invitation emails (today the admin shares the sign-in link)

**To win and run the pilot**
- [ ] Supplier cost recovery: debit note with its evidence when the cause is a supplier lot
- [ ] The twin shows live readings from synced tags on a built plant
- [ ] MQTT (Sparkplug B) connector for Ignition MQTT setups
- [ ] Security pack: data retention and deletion, backups, error monitoring, answers to a client security questionnaire

**After the pilot converts**
- [ ] Early warnings: a tag drifting towards its limit raises an alert (email, Teams, ServiceNow)
- [ ] Choice of AI model: Claude, Amazon Ergo on Bedrock, or on the client's own servers
- [ ] Usage metering per workspace, for usage-based pricing
- [ ] Reading STEP CAD files (needs a CAD kernel on the server)

## Research library

Standards, record types and plant clusters by industry: [automotive](research/automotive.md), [discrete assembly](research/discrete-assembly.md),
[components](research/components.md), [process industries](research/process-industries.md), [high-tech](research/high-tech.md),
[cross-cutting, including PLM and engineering change](research/cross-cutting.md).
