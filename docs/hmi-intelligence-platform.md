# HMI Intelligence OS — Physical AI platform concept

**Status: product strategy and architecture proposal. Not an implemented capability.**

## 1. Vision

Build a vendor-neutral Human–Machine Interaction intelligence layer for physical AI systems. It helps people, robots, autonomous vehicles and industrial equipment perceive shared context, understand intent, coordinate tasks and improve from verified interaction outcomes.

The platform is not another chatbot, robot foundation model, PLC/SCADA replacement or general-purpose digital twin. It is the interaction, context, policy and evidence layer between people and physical systems.

**North-star loop:** observe → interpret → coordinate → authorize → act → verify → learn.

## 2. Initial wedge: manufacturing, expandable to physical AI

Start in manufacturing because this repository already has simulated plants, machine/tag histories, quality investigations, an ISA-95-oriented plant model, a 3D twin, connectors and evidence-led approvals. Expand later to warehouse robotics, mobile robots, autonomous mobility and other human-supervised physical systems. Do not attempt a universal robotics platform in the first release.

### Initial user journeys

1. Operator asks why press 4 vibration is rising. The system resolves the machine, retrieves permitted tag history, alarms, maintenance and quality records, then explains evidence and uncertainty.
2. Technician asks for a diagnostic procedure. The system retrieves the approved work instruction, checks machine state and role permissions, and presents steps; it does not bypass lockout/tagout or safety procedures.
3. Robot/AMR and human coordinate a material movement. The platform communicates task intent, zone occupancy, handoff state and exception status through approved interfaces.
4. Supervisor reviews recurring interaction failures: misunderstood commands, repeated overrides, near misses, long handoffs and unresolved alarms.

## 3. Product architecture

| Plane | Responsibilities | Example interfaces / technologies |
|---|---|---|
| Interaction adapters | Voice, push-to-talk, touch, HMI events, wearable input, camera-derived events | WebSocket, REST, MQTT, ROS 2 topics/actions |
| Perception and event normalization | Speech-to-text, object/person/pose events where lawful, timestamps, confidence and source metadata | STT, computer vision, edge inference |
| Context and identity | Resolve person, role, machine, station, work order, product, location and current task | Plant config, ISA-95 concepts, identity provider |
| Interaction memory | Session state, task history, event timeline and permission-scoped knowledge | PostgreSQL, object storage, event log |
| Knowledge and evidence | Link events to tags, alarms, work instructions, maintenance, BOM/ECO and quality cases | Plant ontology, GraphBuilder, MultiCubeRAG |
| Intent and orchestration | Intent classification, task planning, tool selection, dialogue state and exception handling | Policy-constrained state machine / LangGraph |
| Safety and policy control plane | Authentication, authorization, risk tier, interlocks, human confirmation, rate limits and audit | RBAC/ABAC, policy engine, signed approvals |
| Execution adapters | Read-only telemetry first; later approved commands through vendor safety interfaces | OPC UA read, MQTT, ROS 2, vendor APIs |
| Evaluation and learning | Interaction quality, task success, grounding, safety events, feedback and regression datasets | Golden traces, offline evaluation, model registry |

### Runtime flow

1. Capture an interaction with source, timestamp and consent/notice context.
2. Normalize it into a versioned interaction event.
3. Resolve person, machine, task and location against authorized host context.
4. Retrieve operational evidence; preserve source IDs, timestamps and revisions.
5. Produce intent and a proposed next step with confidence and evidence.
6. Apply policy and risk classification before any tool or execution request.
7. For high-impact actions, require authorized human approval and machine-side safety interlocks.
8. Verify resulting machine/event state independently.
9. Store outcome and evaluation trace for audit and controlled improvement.

### Canonical interaction event

Versioned event fields: event_id, schema_version, tenant_id, workspace_id, occurred_at, received_at, source_device, source_channel, actor_ref, actor_role, session_id, task_id, machine_ref, station_ref, location_ref, work_order_ref, modality, normalized transcript/gesture/event, inferred intent, entities, confidence, model/version metadata, evidence_refs, proposed_action, risk_tier, policy_decision, approval_ref, execution_ref, observed_outcome, verification_status, trace_id, retention_class and audit metadata.

Do not store raw audio/video by default. Prefer derived events and short, configurable retention when raw media is necessary and lawfully collected. Enforce tenant isolation, purpose limitation, access logging and deletion policies.

## 4. Safety model: capability grows by risk tier

| Tier | Capability | Release rule |
|---|---|---|
| 0 — Observe | Read telemetry, HMI events and permitted records | Read-only credentials and source ACLs |
| 1 — Explain | Answer questions and show evidence | Grounded answers, uncertainty and provenance |
| 2 — Recommend | Suggest diagnostic or task plan | Approved procedures, role checks and explicit operator choice |
| 3 — Prepare | Prepare command/workflow without executing | Preview, validation, authorization and human approval |
| 4 — Execute | Execute bounded physical action | Separate safety case, machine-side interlocks, emergency stop, allowlists, rate/zone constraints, independent verification and recovery plan |

**MVP is Tier 0–2 only.** No LLM-generated direct PLC writes, safety-system control, bypass of guards, safety-critical autonomous decisions or unsupervised actuation. Safety logic remains in certified/validated machine and robot controllers; this platform does not replace it.

## 5. Differentiation

- Cross-vendor interaction layer: normalize human intent and machine feedback across equipment, robot and enterprise systems.
- Evidence-grounded interaction: answers cite machine telemetry, alarms, work instructions and quality/maintenance records.
- Operational context graph: connect actor, task, machine, product, work order, procedure, event and outcome.
- Safety-by-architecture: separate perception/reasoning from policy authorization and machine-side safety controls.
- Closed-loop verification: distinguish command requested, command accepted, physical state changed and outcome verified.
- Interaction dataset flywheel: convert reviewed, permissioned traces into evaluation and improvement datasets; no cross-tenant training by default.
- Works with existing systems: complements MES, SCADA, PLC, QMS, PLM, ROS 2 and digital twins instead of replacing them.

## 6. MVP: one simulated automotive cell

Build a demonstrable operator-to-machine copilot using the existing virtual plant twin and investigation backend.

### MVP scope

1. Select one existing simulated automotive plant and 3–5 machines/stations.
2. Add push-to-talk browser input and speech-to-text; support typed input for deterministic tests.
3. Resolve references such as press 4, the last batch and this alarm using current plant/twin context.
4. Read machine readings, alarms, maintenance events, quality records and approved procedures from existing host APIs.
5. Answer questions with source citations, timestamps, confidence and explicit unknowns.
6. Recommend approved diagnostic steps; require operator confirmation before any workflow transition.
7. Persist normalized interaction events and show a replay/timeline in the UI.
8. Evaluate with 50–100 scripted interactions, including ambiguity, wrong-machine references, stale data, missing evidence and unauthorized users.

### MVP acceptance criteria

- At least 90% correct intent classification on the curated test set.
- At least 95% correct machine/station resolution on unambiguous test prompts.
- Every operational claim traces to a source record or is explicitly marked unverified.
- Zero physical write/actuation paths in MVP; automated tests prove the boundary.
- Tenant/workspace and role checks apply to every retrieved record and interaction trace.
- P95 response latency target below 5 seconds for text/structured-data questions on the agreed demo environment.
- Interaction replay reproduces the same evidence set and policy decision from a saved trace.

These are proposed targets, not measured results.

### Explicitly out of MVP

Humanoid control, autonomous navigation, camera-based worker identification, emotion inference, continuous raw audio/video recording, cross-customer model training, real PLC writes and safety-critical autonomous decisions.

## 7. Fit with this repository and adjacent projects

This repository remains the customer-facing host application and system of record.

- **AutomotiveManufacturing:** owns tenant/workspace identity, connectors and credentials, plant configuration, permissions, source records, deterministic validation, evidence ledger, approvals, audit and user experience.
- **Virtual plant twin (twin/):** supplies simulated machines, stations, state and visual context for the first demonstrator. It remains a simulator, not a live digital twin.
- **Investigation backend (investigation/):** supplies existing machine/tag history, alarms, quality, maintenance and evidence retrieval where available.
- **MultiCubeRAG:** remains the retrieval/fusion layer for documents and source evidence; do not create a competing RAG engine here.
- **GraphBuilder / plant ontology:** owns reusable relationship and ontology capabilities; the host resolves and authorizes entities.
- **Manufacturing_Jepa:** remains a separate research/representation-learning project. Do not make the HMI MVP depend on an untrained or non-production JEPA service.

Proposed future code boundaries (not created by this strategy document):

- investigation/src/qinv/hmi/: event schemas, session/context resolution, intent contracts, policy decisions and trace persistence.
- investigation/src/qinv/hmi/adapters/: voice/browser, twin simulator, MQTT/OPC UA read adapters and later ROS 2 integration.
- investigation/src/qinv/hmi/evaluation/: golden interaction traces, graders and regression reports.
- twin/: demo interaction UI and replay panels, consuming host APIs rather than owning identity or policy.

## 8. Business model

Start as enterprise software with a paid design-partner pilot, then expand to platform licensing.

| Offer | Pricing metric | Illustrative pricing hypothesis |
|---|---|---:|
| Discovery / design-partner pilot | One cell, 4–6 weeks, agreed success criteria | ₹5–12 lakh fixed pilot |
| Site platform | Per plant/site per year, base connectors and admin | ₹12–30 lakh/year |
| Interaction volume | Included allowance, then tiered event/processing bands | Negotiated by volume |
| Connector packs | Per connector family or site | ₹2–8 lakh/year |
| Advanced modules | Robotics/ROS 2, multimodal edge, analytics, regulated audit | Additional annual module fee |
| Enterprise deployment | Private cloud/on-prem, SSO, support, SLAs and governance | Custom annual contract |

All figures are early hypotheses for customer discovery, not validated market prices. Price against measurable outcomes: reduced troubleshooting time, faster operator onboarding, fewer repeated errors, shorter downtime and better auditability. Avoid charging per raw audio/video minute as the primary metric; align pricing to value and predictable site usage.

## 9. Go-to-market and proof

1. Demonstrate on the existing simulated automotive plant; label every data source as simulated.
2. Interview 5–10 plant operations, maintenance and EHS leaders; validate the highest-frequency, lowest-risk interaction.
3. Secure one design partner with read-only access to a bounded cell and approved procedures.
4. Baseline troubleshooting time, repeat questions, time-to-find-evidence and escalation rates.
5. Run a 4–6 week pilot with human-reviewed recommendations and a documented safety boundary.
6. Convert only when operational value, security, adoption and support costs are evidenced.

## 10. Key risks and mitigations

- Wrong context / machine resolution: require confirmation when ambiguous; display resolved machine and evidence.
- Hallucinated procedures: retrieve only approved documents; cite version and owner; abstain when evidence is absent.
- Unsafe action: keep MVP read-only/recommendation-only; later execution requires a separate safety case and machine-side controls.
- Worker privacy: minimize raw media, provide notice, role-based access, retention limits and worker/works-council review where applicable.
- Vendor fragmentation: adapter contracts and conformance tests; never assume one protocol covers every machine.
- Pilot economics: choose a measurable, high-frequency task and avoid custom integrations without reusable value.

## 11. Decisions to validate

- First interaction: operator troubleshooting, maintenance guidance or human–robot handoff.
- First modality: push-to-talk voice plus text fallback.
- First physical interface: simulated twin only, then read-only OPC UA/MQTT.
- First customer: automotive component or discrete-assembly plant.
- First commercial outcome: lower mean time to diagnose and faster evidence-backed resolution.

**Positioning:** HMI Intelligence OS is the context, evidence, policy and learning layer for safe human collaboration with physical systems. The initial product is a read-only, evidence-grounded manufacturing interaction copilot; the broader platform is a staged roadmap, not a claim of existing robot-control capability.