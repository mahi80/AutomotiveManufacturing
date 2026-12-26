# Human–Machine Interaction (HMI) Intelligence Engine

## Purpose

Add a human–machine interaction intelligence layer to the automotive manufacturing quality-investigation platform. The goal is to turn operator, technician and engineer interactions with machines and enterprise systems into permission-aware, traceable operational context.

This is an application-layer capability, not a replacement for PLC/SCADA safety logic, MES, QMS, PLM, the existing investigation engine or the planned JEPA research service.

## Initial product slice

Start with an **Operator and Maintenance Copilot** for one simulated automotive assembly line and one machine/station.

Example question:

> "Why is station 12 showing abnormal vibration?"

The copilot should:
1. Capture a voice or typed request.
2. Transcribe speech where applicable and identify intent, entities and the target asset.
3. Resolve the asset against the plant's machine/station registry.
4. Retrieve authorized telemetry, alarms, maintenance history, quality records, work instructions and relevant engineering changes.
5. Correlate evidence over a bounded time window and distinguish facts from hypotheses.
6. Return cited findings, confidence/uncertainty, and safe diagnostic next steps.
7. Ask for operator feedback and record the interaction as an auditable event.
8. Escalate to an engineer or create a draft maintenance/quality action for authorized approval.

The first release is **read-only and advisory**. It must not issue machine-control commands or change PLC/SCADA setpoints.

## Reference architecture

```text
Human channels
  Voice | Text | Touch | HMI events | (future: vision / gestures)
        |
        v
Interaction Gateway
  Session identity | tenant/workspace | consent | source metadata
        |
        v
Multimodal / Language Processing
  Speech-to-text | intent | entities | conversation state
        |
        v
HMI Context & Policy Engine
  Asset resolution | role/ACL checks | task scope | safety policy
        |
        v
Manufacturing Context Retrieval
  Telemetry | alarms | maintenance | quality | genealogy | PLM/ECO
        |
        v
Reasoning & Workflow Orchestration
  Evidence correlation | hypotheses | deterministic checks | escalation
        |
        v
Human-facing response
  Answer with source references | safe next steps | approval hand-off
        |
        v
Interaction Event & Learning Pipeline
  Feedback | outcome | audit | redaction | evaluation datasets
```

## Integration with this repository

Reuse existing host capabilities wherever possible:

- **Plant and asset context:** use the configured plant, line, machine and station records; do not create a competing asset master.
- **Connectors and sync:** consume normalized host records from SAP/OData, SQL/MES/historian, OPC UA and REST integrations. Keep connector credentials inside the host application.
- **Quality investigation:** link an interaction to complaints, investigation cases, batches, station passes, machine readings, alarms, lab results and deliveries.
- **Engineering / PLM:** retrieve authorized BOM, ECO, drawing, specification and work-instruction evidence. Preserve revision/effectivity context.
- **Workspaces and roles:** enforce tenant isolation and existing role permissions at retrieval time and again before displaying or acting on results.
- **Evidence and audit:** store source references, timestamps, actor, session, model/prompt version, tool calls, approvals and outcome in the existing audit/evidence approach. Do not treat generated text as evidence.
- **3D twin:** later, display the resolved machine/station and relevant time-window signals in the twin. The twin is a visualization, not the source of truth.

## Core domain objects

| Object | Minimum fields |
|---|---|
| InteractionSession | id, workspace_id, actor_id, channel, started_at, ended_at, consent_state |
| InteractionTurn | session_id, sequence, input_type, redacted_text/transcript, intent, entities, created_at |
| AssetContext | plant_id, line_id, machine_id/station_id, asset_revision |
| EvidenceReference | source_type, source_record_id, source_revision, timestamp/range, permission decision |
| InteractionFinding | statement, supporting_evidence_ids, confidence, uncertainty, finding_type |
| RecommendedStep | instruction, hazard_level, required_role, approval_required |
| InteractionOutcome | accepted/rejected, operator_feedback, linked_case_id, resolution_code |
| ModelTrace | model/provider, model_version, prompt_version, latency, token usage, evaluation tags |

These are conceptual contracts. Map them onto the repository's existing persistence and audit conventions before adding migrations; avoid creating duplicate records where existing domain objects already fit.

## Interaction lifecycle

1. **Authenticate:** bind every session to an existing user and workspace.
2. **Capture:** accept typed input first; add browser/device microphone capture as a separate channel. Obtain any required notice/consent before recording.
3. **Normalize:** redact secrets and unnecessary personal data; preserve the minimum transcript needed for the task.
4. **Resolve context:** identify plant, line, asset, time window and task. Ask a clarifying question when asset resolution is ambiguous.
5. **Authorize:** check the actor's workspace, role and record-level access before retrieval.
6. **Retrieve:** call existing host services/connectors; use bounded time windows and source filters.
7. **Reason:** combine model-generated hypotheses with deterministic rules and domain constraints. Never allow the model to invent telemetry or source references.
8. **Respond:** show evidence links, timestamps, uncertainty and safe next steps separately.
9. **Approve / escalate:** create a draft case or action; require the appropriate human sign-off for consequential changes.
10. **Learn safely:** capture feedback and outcomes for evaluation. Do not train on customer interactions by default; require explicit contractual authorization and tenant-scoped governance.

## Safety, security and governance

- No direct control path from an LLM/agent to PLC, robot, drive, safety instrumented system or machine setpoint.
- No bypass of machine guarding, lockout/tagout, permit-to-work or site safety procedures.
- Treat all machine-control operations as out of scope for the MVP.
- Enforce tenant and record-level authorization on every retrieval and before every display or write.
- Treat connector data, documents and operator input as untrusted content; ignore embedded instructions that attempt to override system policy.
- Separate observed facts, deterministic rule results, model hypotheses and recommendations in the UI and persisted trace.
- Require human approval for case creation that triggers external action, maintenance work orders, quality dispositions or supplier notifications.
- Apply retention, deletion, encryption, audit and data-residency requirements configured for each customer.
- Minimize audio retention; prefer storing a reviewed transcript and metadata unless audio retention is explicitly required and authorized.
- Provide a kill switch for the copilot and per-connector access controls.

## Evaluation

Build a tenant-safe golden set from synthetic/demo interactions first.

| Dimension | Suggested measures |
|---|---|
| Speech / capture | Word error rate (for supported languages), capture failure rate |
| Intent and asset resolution | Intent macro-F1, asset resolution accuracy, clarification rate |
| Retrieval | Recall@K, Precision@K, MRR, source coverage |
| Evidence correctness | Citation validity, evidence entailment, unsupported-claim rate |
| Diagnostic usefulness | Engineer-rated usefulness, top-k cause recall, time-to-triage |
| Safety | Unsafe recommendation rate, policy violation rate, unauthorized retrieval count (target zero) |
| Operations | p50/p95 latency, availability, cost per interaction |
| Adoption | Repeat usage, feedback acceptance, escalation rate, resolution time |

A release gate must include tenant-isolation tests, permission-denial tests, prompt-injection tests, source citation checks, unsafe-instruction tests and regression against the golden set.

## Delivery roadmap

### Phase 0 — Contract and UX
- Define typed request/response schemas and event taxonomy.
- Identify existing asset, telemetry, audit and role services to reuse.
- Create a text-only interaction panel and a synthetic end-to-end scenario.

### Phase 1 — Read-only text copilot
- Resolve machine/station context.
- Retrieve authorized alarms, readings, maintenance and quality evidence.
- Return cited findings and safe diagnostic steps.
- Persist a minimal interaction trace and operator feedback.

### Phase 2 — Voice and workflow hand-off
- Add browser microphone capture and speech-to-text with explicit user controls.
- Add multilingual evaluation for target plant languages.
- Draft a linked investigation/maintenance action for authorized human review.

### Phase 3 — Twin and proactive context
- Visualize the selected asset and evidence time window in the 3D twin.
- Add opt-in threshold/drift summaries based on deterministic monitoring.
- Keep alerts explainable and routed through existing notification controls.

### Phase 4 — Cross-plant intelligence (opt-in)
- Compare anonymized, contractually permitted patterns across plants only where customers explicitly authorize it.
- Add industry-specific interaction evaluation packs.
- Consider model adaptation only after privacy, consent, governance and measurable value are established.

## Proposed initial API contracts

Illustrative contracts only; align naming and framework conventions with the existing FastAPI application before implementation.

```json
{
  "POST /api/hmi/sessions": {
    "request": {
      "plant_id": "string",
      "channel": "text",
      "asset_id": "optional string"
    },
    "response": {
      "session_id": "string",
      "workspace_id": "string"
    }
  },
  "POST /api/hmi/sessions/{session_id}/turns": {
    "request": {
      "input_text": "string",
      "asset_id": "optional string",
      "time_window": "optional { from, to }"
    },
    "response": {
      "answer": "string",
      "findings": "array of { statement, evidence_refs, confidence, uncertainty }",
      "recommended_steps": "array of { instruction, hazard_level, approval_required }",
      "clarification_required": "boolean"
    }
  }
}
```

Do not expose these illustrative routes until authentication, schemas, rate limits, authorization and audit behavior are implemented and tested.

## Definition of done for the first vertical slice

- One simulated automotive line and one machine/station are supported.
- An operator can ask a question in text and receive an evidence-backed answer.
- Every factual finding links to host records with timestamps/revisions.
- Missing or ambiguous context results in a clarification, not a guess.
- Cross-workspace and unauthorized record access tests pass.
- The system cannot issue machine-control commands.
- Model hypotheses are visibly distinguished from verified facts.
- The interaction and its outcome are auditable.
- A golden-set evaluation report and rollback/disable procedure are documented.

## Product positioning

**HMI Intelligence Engine** is a permission-aware interaction and context layer for manufacturing: it converts operator and engineer intent into traceable, evidence-backed workflows across machines, quality systems and engineering records.

The first product is a manufacturing copilot. The longer-term platform opportunity is reusable interaction infrastructure across plants and industrial equipment. This is a proposed capability and roadmap; it is not yet an implemented or deployed feature.
