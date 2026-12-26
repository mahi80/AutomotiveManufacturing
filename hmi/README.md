# Human–Machine Interaction Intelligence Platform

**Status: proposal only; not implemented.** This proposal extends the existing AutomotiveManufacturing application. The host application remains the system of record for tenants, plant data, connectors, permissions, evidence, approvals and audit.

## 1. Product thesis

Build an industrial HMI intelligence layer that converts permissioned operator/engineer interactions with machines and plant systems into structured, traceable operational knowledge.

It should understand:
- What the person intends to do or understand.
- What the machine and process state was at that moment.
- Which records support an answer or recommendation.
- What happened after the human accepted, rejected or corrected it.

This is more than a voice chatbot: it combines interaction events, machine telemetry, alarms, work orders, SOPs, engineering records and quality history.

## 2. Fit with the existing repository

Reuse, do not duplicate:
- **AutomotiveManufacturing host:** identity, workspaces, roles, connectors/credentials, normalized plant records, deterministic checks, evidence ledger, approvals, audit and UX.
- **Plant Twin:** simulated/connected machine and line context; visualization, not an assumed live control surface.
- **Investigation / Assay:** quality investigations, 8D, CAPA and troubleshooting workflows consume interaction-derived evidence.
- **Intake:** approved SOPs, maintenance notes, control plans and quality records.
- **ISA-95 plant graph:** enterprise/site/area/line/work-cell/equipment, products, batches, roles, events and work orders.
- **Manufacturing_Jepa:** optional future ranking of similar interaction episodes; separate research/model layer, not required for MVP and never an authorization authority.

The HMI layer references host-owned entities and must re-check host permissions for every retrieval and action.

## 3. Product architecture

1. **Channels:** responsive web/tablet HMI, text first; push-to-talk audio next; AR/vision only after governance review.
2. **Capture gateway:** authenticated session API, schema validation, rate limiting and idempotent event ingestion.
3. **Interaction event store:** append-oriented metadata/events plus controlled object-storage references for media, hashes and retention metadata.
4. **Identity and policy:** reuse workspace/role model; enforce least privilege on every context lookup.
5. **Context assembler:** permission-checked retrieval from machine tags, alarms, maintenance/work orders, SOPs, PLM revisions, batch genealogy, quality history and twin state.
6. **Intent/task engine:** classify intents such as explain alarm, diagnose abnormal condition, find work instruction, report defect, request maintenance and shift handover.
7. **Intelligence layer:** retrieval, domain rules, structured extraction, confidence scoring and abstention.
8. **Evidence/decision layer:** cited answer, source revision/time range, deterministic validation, policy check and human confirmation.
9. **Workflow adapters:** create drafts in existing maintenance/quality workflows; no direct control-plane writes in MVP.
10. **Evaluation/observability:** traces, latency, retrieval quality, feedback, model/config versions and audit.

### Core event contract

Each interaction event should carry: interaction/session IDs; tenant and actor references; role; plant/line/equipment/work-order references; event type; occurred/received timestamps; source and schema version; correlation ID; payload reference; consent/notice context; sensitivity and provenance.

Keep raw media out of event rows. Store only controlled references and hashes. Never put credentials or unnecessary personal data in model context.

### Logical flow

Human interaction → authenticated session → normalized event → permission-checked plant context → intent/task extraction → retrieval and deterministic rules → cited recommendation → human decision → approved host workflow → outcome and feedback → evaluation.

## 4. MVP: one automotive assembly-line use case

**User story:** An operator asks, "Why is station 12 reporting abnormal vibration, and what should I check?"

1. Operator opens an authenticated session and selects a simulated plant/line/station.
2. Text request is captured (push-to-talk follows later).
3. System resolves station 12 and checks access.
4. Context engine retrieves recent vibration tags/alarms, machine limits, related maintenance cases, work instructions and quality events.
5. Intent engine classifies a troubleshooting request and extracts equipment/time window.
6. Rules check thresholds and telemetry freshness; retrieval returns source-linked evidence.
7. Assistant provides a concise explanation, uncertainty and safe inspection checklist with citations.
8. Operator accepts, rejects, corrects or escalates; feedback is recorded.
9. Optional: create a draft maintenance request, requiring authorized human submission.
10. Interaction and outcome are auditable and replayable against a golden evaluation set.

### MVP scope

**In scope:** text interaction, session API, event schema, one simulated automotive station, read-only machine context, selected SOP/maintenance/quality records, intent/entity extraction, evidence-grounded answer, abstention, feedback, audit and replay/evaluation.

**Out of scope:** always-on recording, emotion or worker productivity scoring, biometric identification, autonomous PLC/SCADA/robot control, machine setpoint changes, safety-interlock changes and general multi-industry ontology.

### Acceptance gates

- Tenant/role isolation tests pass; no cross-workspace retrieval.
- Every factual machine/maintenance claim links to a source and timestamp.
- Stale or missing telemetry is disclosed.
- Ambiguous equipment or low confidence triggers clarification/abstention.
- Advisory path cannot invoke machine-control actions.
- Any workflow submission requires human approval and audit.
- Golden-set intent, entity and evidence metrics are published with error analysis.
- Feedback and interaction replay work end to end.

## 5. Differentiation

1. **Operational context, not generic chat:** connect intent to ISA-95 equipment, machine state, batch genealogy, work orders, PLM revisions and quality evidence.
2. **Evidence-first answers:** recommendations trace to source records, revisions and time ranges; the system can abstain.
3. **Closed-loop workflows:** convert interactions into maintenance drafts, shift handovers and quality-investigation inputs.
4. **Digital-twin grounding:** use simulated plants for repeatable scenarios before customer connectivity.
5. **Governed human approval:** reuse tenant ACLs, deterministic checks, named sign-offs and audit.
6. **Evaluated interaction data:** create curated, permissioned episodes and measurable quality datasets, not an ungoverned recording lake.

The defensible asset is the combination of domain ontology, permissioned interaction/evidence graph, evaluation corpus and workflow integrations—not the chat UI or a single LLM.

## 6. Business model hypotheses

These are packaging hypotheses to validate in pilots, not market-validated prices.

- **Paid discovery/integration pilot:** fixed scope, one line, one or two use cases, baseline metrics.
- **Site subscription:** annual platform fee by plant/site, with included users and interaction volume.
- **Usage tier:** metered interactions or audio minutes above allowance.
- **Enterprise connector packs:** validated MES, historian, OPC UA, SAP and PLM integrations.
- **Premium modules:** shift handover, maintenance intelligence, quality investigation, multilingual voice and twin replay.
- **Private deployment/data residency:** enterprise tier where customer requirements justify it.
- **Services:** ontology mapping, SOP curation, integration, evaluation and change management.

Measure ROI against a customer baseline: time-to-diagnosis, mean time to repair, repeat faults, first-time-right maintenance, escalation rate, quality escapes and training time.

## 7. Security, safety and responsible deployment

- Reuse tenant/workspace identity; authorize every read and write.
- Keep connector credentials in the existing encrypted store; never expose them to prompts.
- Minimize personal data; pseudonymize actor references in analytics where practical.
- Provide visible capture indicators, purpose limitation, retention and deletion controls.
- Do not infer emotion, health, protected traits or worker productivity.
- Treat model output as untrusted; validate tool arguments against schemas and policy.
- Separate advisory and execution paths. MVP has no machine-control capability.
- Any future control integration requires plant safety review, OT segmentation, risk assessment and explicit customer approval.
- Audit model/config version, evidence IDs, policy decisions, confirmation and workflow outcome.

## 8. Suggested repository structure

Subject to checking existing package conventions before implementation:

    hmi/
      README.md
      docs/
        product-brief.md
        architecture.md
        threat-model.md
        data-governance.md
        evaluation-plan.md
        api-contract.md
      schemas/
        interaction-event.schema.json
        intent-result.schema.json
        context-bundle.schema.json
        recommendation.schema.json
      src/
        capture/
        sessions/
        normalization/
        context/
        intent/
        retrieval/
        policy/
        evaluation/
        feedback/
      tests/
        fixtures/
        contract/
        tenant-isolation/
        safety/

Initially keep modules within the existing FastAPI application. Do not introduce a microservice fleet, message broker or new vector database until measured scale or deployment boundaries justify it.

## 9. Delivery roadmap

| Phase | Deliverable | Exit gate |
|---|---|---|
| 0 — Design | Product brief, event contract, threat model, golden scenarios | Architecture and data governance reviewed |
| 1 — Simulated text MVP | One station, sessions, context, cited answer, feedback | End-to-end demo and tenant/safety tests |
| 2 — Workflow | Draft maintenance request and shift handover | Role checks, human confirmation, audit |
| 3 — Voice | Push-to-talk, transcription, noise handling | Consent UX and speech evaluation |
| 4 — Pilot | One real plant, read-only historian/MES/CMMS context | Customer security and plant acceptance |
| 5 — Platform | Multi-site ontology and reusable connectors | Proven repeatability and ROI |

## 10. Metrics

Intent macro-F1 and per-intent precision/recall; equipment resolution accuracy; evidence precision/citation coverage/freshness; unsupported-claim and safe-abstention rates; permission-denial correctness; zero cross-tenant leakage; p50/p95 latency; operator acceptance/correction/escalation; time-to-diagnosis and maintenance cycle time; pilot ROI against baseline.

## 11. Open decisions before implementation

- Which simulated automotive plant/station becomes the first golden scenario?
- Which machine tags and SOP/maintenance records already exist in the current schema?
- Embed the first interface in the existing web app or make a dedicated tablet view?
- Which host workflow receives the first draft: maintenance request, quality case or shift handover?
- What retention and consent policy applies to text and any future audio?

**Implementation principle:** prove one evidence-grounded, read-only operator workflow in the existing host application before extracting services or expanding to other plants.
