# Universal Human–Machine Interaction Intelligence Platform

**Status: product strategy and target architecture only.** This document describes a proposed platform. It does not claim that the platform, its services, connectors, agents, or runtime integrations are implemented or deployed.

## 1. Product thesis

Build a reusable intelligence layer that helps organisations understand, govern, evaluate and improve interactions between people and machines, software, robots, AI agents and connected environments.

The platform turns interaction events into permissioned, contextual and auditable intelligence:

1. Capture an interaction through approved channels.
2. Interpret intent and relevant context.
3. Resolve the people, devices, software, assets and processes involved.
4. Recommend or execute an authorised next step.
5. Verify the result and capture feedback.
6. Evaluate interaction quality and improve the system under governance.

The platform is not a universal chatbot, a foundation model, or an unrestricted autonomous controller. It is an interoperable interaction data, context, evaluation and orchestration layer.

## 2. Scope and interaction domains

The long-term platform should support multiple domains through adapters and domain packs:

| Domain | Interaction examples | Domain pack examples |
|---|---|---|
| Physical machines and equipment | Voice, touch, controls, telemetry, alarms, maintenance | Machine identity, operating states, safety procedures |
| Enterprise software | UI actions, API events, workflow commands, documents | ERP, CRM, PLM, MES, ITSM |
| AI agents | Delegation, approvals, tool calls, results, handoffs | Agent identity, tool permissions, task contracts |
| Robots and autonomous systems | Human instructions, robot status, handover, exception handling | Robot capabilities, zones, safety state |
| Smart environments | Occupancy, environmental sensors, access and control events | Building, device, location and policy context |
| Mobility and vehicles | Driver commands, vehicle feedback, diagnostics, service events | Vehicle, trip, diagnostic and service context |

A deployment enables only the domains and modalities required by its customer. Universal means a common platform contract, not collecting every possible signal.

## 3. Reference architecture

```mermaid
flowchart TB
  H[Humans and authorised operators]
  M[Machines, robots, vehicles and sensors]
  S[Software, enterprise apps and AI agents]
  H --> C
  M --> C
  S --> C
  subgraph EDGE[Capture and edge layer]
    C[Interaction adapters]
    N[Normalisation, buffering and redaction]
    C --> N
  end
  N --> BUS[Event gateway and schema registry]
  BUS --> ID[Identity, consent and policy enforcement]
  ID --> PER[Multimodal perception and event extraction]
  PER --> CTX[Context and interaction graph]
  CTX --> MEM[Permissioned interaction memory]
  CTX --> ORCH[Intent and workflow orchestration]
  MEM --> ORCH
  ORCH --> TOOLS[Approved tools and domain connectors]
  TOOLS --> VERIFY[Outcome verification and evidence ledger]
  VERIFY --> UX[Human review, feedback and audit]
  UX --> EVAL[Evaluation, analytics and improvement]
  EVAL --> PER
  EVAL --> ORCH
```

### 3.1 Capture and adapter layer

Connectors capture only permitted interaction data:
- Audio transcripts and speech metadata, where recording/transcription is authorised.
- UI and application events through explicit SDKs or supported APIs.
- Machine, robot and vehicle telemetry through approved gateways.
- Images, video frames and spatial/gesture events where required.
- Agent task requests, tool calls, outputs and human approvals.
- Documents and workflow records that provide interaction context.

Adapters must preserve source identity, event time, device identity, tenant, collection purpose and source provenance. Support edge buffering and offline operation where connectivity is intermittent.

### 3.2 Event gateway and canonical interaction schema

Normalise events into a versioned, domain-neutral envelope. A proposed event includes:

| Field | Meaning |
|---|---|
| event_id | Globally unique event identifier |
| tenant_id / workspace_id | Security boundary |
| session_id / interaction_id | Interaction grouping |
| actor | Human, service, agent or device identity |
| target | Machine, application, agent, asset or environment |
| modality | Voice, text, UI, gesture, sensor, vision, API |
| event_type | Command, observation, response, approval, outcome |
| event_time | Source timestamp plus ingestion timestamp |
| intent | Parsed intent, confidence and model/version |
| context_refs | Permissioned references to relevant entities and records |
| payload_ref | Pointer to encrypted payload, not necessarily inline raw data |
| policy | Purpose, consent, retention and access labels |
| provenance | Source connector, source event and transformation lineage |
| outcome | Pending, succeeded, failed, rejected or unknown |

Use schema versioning, idempotency keys, replay controls, dead-letter handling and contract tests. Do not assume that all modalities can be losslessly converted into one representation.

### 3.3 Identity, privacy and policy plane

Security and governance are platform capabilities, not add-ons:
- Tenant/workspace isolation and least-privilege RBAC/ABAC.
- Distinguish human identity, service identity, agent identity and device identity.
- Explicit purpose limitation and consent/notice appropriate to the deployment.
- Configurable capture minimisation, redaction, retention and deletion.
- Encryption in transit and at rest; managed secrets and key rotation.
- Audit every access, export, inference request, tool call, approval and policy decision.
- No cross-tenant training or memory reuse by default.
- Customer-controlled data residency and deployment options where commercially required.
- Human review for consequential, safety-related or ambiguous actions.

Raw audio/video should not be retained by default merely because an interaction was processed. Prefer derived events and short-lived payload references when feasible.

### 3.4 Multimodal perception and intent

Pluggable models and deterministic parsers can provide:
- Speech recognition, diarisation where justified, and language detection.
- Text, UI and workflow event interpretation.
- Vision and spatial event extraction.
- Device-state and time-series event interpretation.
- Intent, entities, task constraints and confidence.
- Uncertainty detection and requests for clarification.

Model outputs are hypotheses with provenance and confidence, not authoritative facts. Keep model/provider choice replaceable and evaluate each modality independently.

### 3.5 Context and interaction graph

Build a permissioned graph connecting:
- People, roles, teams and service identities.
- Machines, robots, vehicles, applications and agents.
- Locations, processes, work orders, assets and documents.
- Sessions, commands, observations, approvals and outcomes.
- Skills, procedures, policies and versions.

The graph should resolve context and relationships, not bypass source-system permissions. Every returned record must be re-fetched or re-authorised by its owning connector before it is presented as verified evidence or used for an action.

### 3.6 Interaction memory

Maintain scoped, time-aware memory at session, user, team, asset and organisation levels only where permitted. Memory entries require source provenance, access policy, retention expiry and correction/deletion handling. Do not infer sensitive personal attributes or build employee surveillance profiles. Customer policy must determine what is stored and who can see it.

### 3.7 Intent and workflow orchestration

An orchestration layer converts validated intent into a task plan:
1. Resolve the actor, target, context and policy.
2. Classify the requested operation and risk.
3. Select an approved workflow or tool.
4. Validate arguments against typed contracts.
5. Require confirmation/approval when policy says so.
6. Execute with idempotency, timeouts and bounded retries.
7. Verify the outcome from the source system.
8. Record evidence, decision and audit trail.

The model must never invent tool permissions. Default to read-only. Physical control, financial transactions, access control and other consequential actions require domain-specific safety cases, explicit authorisation and independent interlocks. A language model must not be the safety controller.

### 3.8 Evaluation and learning engine

Evaluate the full interaction lifecycle, not just model text quality:
- Intent accuracy and calibrated confidence.
- Entity and context resolution accuracy.
- Task completion and verified outcome rate.
- Human correction and escalation rate.
- Unsafe/unauthorised action prevention.
- Latency, availability and cost per completed interaction.
- Provenance completeness and audit coverage.
- Fairness and quality across supported languages, accents, roles and environments where applicable.

Use consented, curated and tenant-scoped feedback. Separate offline evaluation, customer-specific adaptation and global model improvement. No automatic production learning from customer data without explicit contractual and governance approval.

## 4. Platform services and proposed repository boundaries

The platform can be decomposed into these logical services. These are target boundaries, not a claim that separate deployable services already exist.

| Service | Responsibility |
|---|---|
| interaction-gateway | SDKs, adapters, event ingestion and schema validation |
| identity-policy | Tenant identity, access decisions, consent and policy |
| perception | Speech, vision, UI and sensor event extraction |
| context-graph | Entity resolution and relationship queries |
| interaction-memory | Permissioned, time-bounded memory |
| orchestration | Intent routing, task plans, tool contracts and approvals |
| connector-runtime | Governed integrations with customer systems |
| evidence-audit | Provenance, outcome verification and tamper-evident audit |
| evaluation | Golden datasets, metrics, regression and feedback |
| developer-platform | SDKs, APIs, webhooks, schemas and domain packs |

A practical implementation can begin as a modular monolith with clear interfaces, then split services only when scale, isolation or deployment requirements justify it.

### Relationship to this repository

This repository, `AutomotiveManufacturing`, should remain the manufacturing customer application and system of record. It already owns plant workflows, connectors, workspaces, approvals, evidence and the 3D plant twin.

The HMI platform should be introduced as a **shared platform capability with a manufacturing domain adapter**, not as a rewrite of the existing application:
- Reuse the existing host application's authentication, workspace boundaries, connectors and approval controls.
- Add a manufacturing interaction adapter for operator/engineer voice, UI actions, machine observations and workflow events.
- Link interactions to existing plant entities: machine, line, station, batch, work order, complaint, investigation, ECO and evidence.
- Preserve the current read-only source-system boundary. Do not add PLC, SAP, MES or other source-system write-back as part of the MVP.
- Re-fetch and re-check tenant and document permissions before using graph or memory references as evidence.
- Keep the existing evidence ledger and engineer sign-off authoritative for quality conclusions.
- Keep Manufacturing_Jepa separate as a future representation/ranking service; it is not the HMI event bus or orchestration authority.

Potential future shared-platform extraction should follow stable contracts and demonstrated reuse across at least two independent domain applications.

## 5. Differentiation and defensibility

The differentiator is not a single speech model or agent framework. It is the combination of:

1. **Cross-modal interaction contract:** one governed event model for voice, UI, APIs, telemetry, vision and agent events.
2. **Contextual interaction graph:** connects what a person said or did to the actual asset, application, process and outcome.
3. **Verified outcomes:** records whether the requested task actually happened, based on source-system evidence.
4. **Policy-aware memory:** retains useful context without turning into uncontrolled surveillance or cross-tenant data pooling.
5. **Evaluation of end-to-end work:** measures correctness, completion, safety, human effort, provenance and cost.
6. **Domain packs:** reusable ontologies, workflows, connectors, policies and evaluation sets for manufacturing, mobility, healthcare, enterprise software and robotics.
7. **Deployment flexibility:** cloud, private cloud and edge patterns for latency, privacy and connectivity needs.

The moat would be trusted integrations, domain semantics, workflow/evaluation assets and customer-approved outcome data—not ownership of raw human recordings.

## 6. MVP: prove one complete interaction loop

Do not attempt universal modality and domain coverage in the first release. Build a domain-neutral core and demonstrate it with two software-first interaction adapters.

### MVP scope

- Versioned interaction event envelope and ingestion API.
- Text interaction adapter and one application/UI event adapter.
- Tenant-aware identity and policy checks.
- Session context with a small permissioned entity graph.
- Intent extraction with confidence and clarification path.
- Read-only tool registry with typed schemas.
- Human approval and outcome verification.
- Evidence/audit record for every interaction.
- Evaluation harness with a curated golden dataset and regression tests.
- Basic operator dashboard: sessions, intents, outcomes, corrections and latency.

Voice can be the next adapter after the text-to-outcome loop is reliable. Physical machine control, continuous employee monitoring, face/voice identity recognition, unrestricted video retention, autonomous robot control and cross-tenant training are explicitly out of MVP scope.

### MVP acceptance criteria

Set numerical thresholds only after a baseline dataset exists. At minimum:
- Every accepted event validates against a versioned schema.
- Tenant isolation tests cover event retrieval, graph queries, memory and tool access.
- Every model output and tool result has provenance and version metadata.
- Every tool invocation is authorised and logged.
- Consequential actions cannot execute without configured approval.
- Task completion is verified from a source response, not inferred from an LLM statement.
- Golden-set intent/context metrics and end-to-end task completion are reported.
- Retention, deletion, export and audit behaviour are tested.
- A kill switch disables orchestration without disabling audit/read-only visibility.

### Suggested delivery sequence

| Phase | Deliverable |
|---|---|
| 0 – Discovery | Select one workflow, users, data sources, threat model and success baseline |
| 1 – Core | Event schema, ingestion, tenant policy, session API and audit |
| 2 – Intelligence | Intent extraction, context graph and read-only tools |
| 3 – Trust | Approval, source verification, evaluation and dashboard |
| 4 – Pilot | Run with a bounded customer workflow; measure quality, effort, latency and cost |
| 5 – Expansion | Add voice, telemetry and domain packs based on validated demand |

## 7. Business model

Use a hybrid enterprise platform model rather than charging only for tokens or raw events.

| Revenue stream | Pricing unit |
|---|---|
| Platform subscription | Per tenant/workspace, annual |
| Interaction volume | Tiered processed interactions or event volume |
| Connected assets/apps | Per connected machine, robot, vehicle or application |
| Domain packs | Annual licence for domain workflows, ontology and evaluation assets |
| Private/edge deployment | Deployment and support fee |
| Enterprise governance | Advanced audit, policy, retention, residency and SSO features |
| Integration services | Fixed-scope onboarding and connector implementation |

Indicative packaging to test with buyers (not market-validated prices):
- **Developer:** free/small usage tier for SDKs and sandbox.
- **Team:** paid workspace with event ingestion, basic context and evaluation.
- **Enterprise:** annual platform licence, private networking, SSO, policy, audit and support.
- **Industry/edge:** enterprise base plus domain pack, connected-asset and edge-runtime pricing.

Avoid pricing solely by number of recorded minutes or video hours; it rewards collecting more data rather than delivering better outcomes. Price around verified workflow value, active integrations and predictable usage tiers.

## 8. Go-to-market strategy

Start with a repeatable, low-risk software workflow where the customer can measure reduced handling time, fewer errors or better task completion. Use manufacturing as the first domain adapter because this repository already contains plant workflows, connectors, evidence and approvals. Prove reuse in a second domain before claiming a universal product-market fit.

Potential initial buyer groups:
- Digital transformation and enterprise architecture leaders.
- Operations and engineering leaders.
- Product owners of enterprise applications and AI agents.
- Robotics and connected-device platform teams.
- Security, privacy and governance stakeholders.

A pilot should have a named workflow owner, customer-approved data sources, baseline metrics, a bounded user group, explicit retention terms and a clear exit/deletion plan.

## 9. Risks and design principles

| Risk | Design response |
|---|---|
| Surveillance or employee profiling | Purpose limitation, transparency, minimisation, role-based access and no productivity scoring by default |
| Hallucinated intent or context | Confidence thresholds, clarification, source provenance and deterministic verification |
| Unsafe physical action | Read-only first; safety-rated controls and independent interlocks outside the LLM |
| Cross-tenant leakage | Tenant-scoped storage, keys, graph queries, tests and no shared memory by default |
| Vendor/model lock-in | Provider-neutral interfaces, model registry and contract tests |
| Excessive data cost | Edge filtering, event sampling, derived features and retention limits |
| Weak business value | Measure verified task outcomes and customer baseline, not interaction counts |

## 10. Product north-star metrics

- Verified task completion rate.
- Human time saved per completed workflow.
- Error/rework reduction.
- Human correction and escalation rate.
- Policy violation and unauthorised action rate (target: zero).
- Provenance and audit completeness.
- Cost per verified successful interaction.
- Time to integrate a new application or domain pack.

## 11. Naming and positioning

Working category: **Human–Machine Interaction Intelligence (HMII)**.

Working product description:

> A governed intelligence infrastructure that captures human–machine interactions, understands intent in context, coordinates approved actions, verifies outcomes and continuously evaluates interaction quality across physical and digital systems.

The name is provisional and should undergo trademark and domain checks before external use.

## 12. Decisions still to validate

- First design partner and highest-value workflow.
- Whether the first release is a modular service inside this repository or a separately deployed platform.
- Required interaction modalities and edge latency.
- Data residency, retention and consent obligations by customer and jurisdiction.
- Initial cloud/model providers and supported deployment topologies.
- Commercial pricing after pilot usage and value baselines are known.

**Current implementation status:** strategy and architecture proposal only. No universal HMI runtime, event gateway, graph service, memory service, evaluation service or general-purpose connector platform is asserted to exist in this repository.
