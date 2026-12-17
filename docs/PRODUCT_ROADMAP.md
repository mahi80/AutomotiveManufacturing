# Manufacturing AI Product Roadmap

**Repository:** `mahi80/AutomotiveManufacturing`  
**Planning baseline:** 17 December 2026  
**Status:** Proposed delivery plan; dates are planning estimates, not commitments.  
**Product strategy:** Turn the existing quality-investigation and plant-intelligence prototype into a repeatable, secure, customer-deployable manufacturing application. Start with automotive suppliers and the quality-investigation workflow; expand across manufacturing only after the first workflow is proven with real customer data.

> **Important status rule:** A capability marked *implemented* below exists in the repository, but is not automatically production-certified or proven against a customer's live systems. Synthetic/demo data must never be presented as customer validation.

## 1. Product outcome and scope

### First sellable outcome

A quality engineer can connect approved, read-only plant data; map and validate the relevant records; investigate a real historical customer complaint; trace the affected batches and deliveries; inspect source-linked evidence; prepare an 8D/CAPA draft; and record an authorised human decision.

The first release is not an autonomous quality authority. It must not release product, place operational holds, contact customers, issue debit notes, or write to ERP/MES/PLM systems without a separately designed, authorised and audited approval workflow.

### Initial buyer and user

- **Economic buyer:** Plant Head, Quality Director / Head of Quality, or operations leader at an automotive Tier-1/Tier-2 supplier.
- **Daily users:** Quality engineers, manufacturing/process engineers and supplier-quality engineers.
- **Technical approvers:** Customer IT, OT/plant engineering, security and SAP/MES administrators.
- **Initial geography:** Automotive supplier clusters in Faridabad–Manesar–Gurugram, followed by Pune–Chakan, subject to customer access and pilot readiness.

### Product principles

1. **Evidence before explanation:** Every material claim must point to source records and fields. If evidence is missing or contradictory, show the gap; do not fabricate a root cause.
2. **Read-only first:** Initial connectors are read-only. Any write-back is a later, separate feature with explicit permissions, approvals, idempotency and audit.
3. **Customer data isolation:** Tenant/workspace isolation, least privilege, secret management, retention and deletion are release gates.
4. **Human accountability:** Engineers own containment, disposition, root-cause acceptance and corrective-action approval.
5. **Measurable value:** Compare the tool against the customer's baseline investigation time, evidence collection effort and engineer-accepted findings.
6. **Modular intelligence:** The host application owns workflows, permissions, source records and evidence. Retrieval, graph and JEPA services return candidates; the host re-fetches and validates them.

## 2. Current baseline (repository inspection)

The repository already contains substantial prototype capabilities:

| Capability | Baseline assessment | Roadmap treatment |
|---|---|---|
| FastAPI application and plant database | Implemented; PostgreSQL and SQLite paths | Harden and test for customer deployment |
| Quality-investigation graph | Implemented; rule-based path available | Validate with customer historical cases |
| Evidence ledger and deterministic field re-check | Implemented | Extend provenance, failure handling and tests |
| 8D draft and human approval flow | Implemented | Validate role permissions and complete D1–D8 lifecycle |
| Batch genealogy and delivery scope | Implemented for supported mapped records | Test against real SAP/MES semantics and edge cases |
| SAP/OData, SQL, OPC UA and REST connector paths | Implemented | Certify supported versions, security and customer connectivity |
| Raw ingestion, mapping and scheduled sync | Implemented | Add robust sync operations, monitoring and recovery |
| Workspaces, teams, roles and activity logging | Implemented | Independent tenant-isolation and authorisation review |
| Plant builder and seven synthetic plant templates | Implemented | Keep demo mode clearly labelled; validate customer-created plants |
| 3D plant twin | Implemented; built-plant view still uses synthetic run data | Connect validated live readings and show freshness |
| Engineering tools and document intake | Prototype/implemented components exist | Select one workflow and validate with customer documents |
| Saved cases and replay/effectiveness evaluation | Implemented according to current README | Make replay the primary pilot benchmark |
| Supplier debit-note evidence | Not yet complete | Deliver after quality evidence workflow is validated |
| MQTT Sparkplug B | Not yet complete | Add based on pilot customer demand |
| JEPA integration | Planned; no production host adapter/model service | Keep separate until offline evaluation passes |

See the repository README, `docs/jepa-integration.md`, `investigation/docs/architecture.md` and `investigation/DEPLOY.md` for implementation details. This roadmap does not imply that the existing connectors have been validated against a customer's live SAP, MES or historian.

## 3. Delivery phases

The durations below are indicative elapsed time after a pilot customer, technical sponsor and access to representative historical data are secured. Phases may overlap, but their exit criteria should not be skipped.

### Phase 0 — Baseline, ownership and release discipline
**Indicative duration:** 1 week  
**Priority:** P0

**Work**
- Freeze a known-good baseline and record the deployed commit, environment variables, database schema version and deployment configuration.
- Create a capability inventory separating implemented, tested with local stand-ins, tested with real protocol equipment, customer-validated and planned.
- Assign an owner to each workstream: product/workflow, backend, connectors/OT, frontend/twin, security/DevOps and customer validation.
- Define supported pilot topology: cloud-hosted or customer-hosted; inbound/outbound network requirements; data residency; read-only identity.
- Establish a release branch, pull-request review, CI checks, dependency scanning and a documented rollback procedure.
- Keep demo/synthetic datasets visibly distinct from customer workspaces and prevent demo data from being mistaken for production evidence.

**Deliverables**
- Baseline architecture and deployment record.
- Capability and risk register.
- Pilot scope, named owners and acceptance-test plan.
- CI/release checklist.

**Exit criteria**
- A clean environment can be deployed from documented instructions.
- A repeatable smoke test passes.
- Every claimed feature has a status and evidence of how it was tested.
- No unresolved critical issue blocks a controlled pilot.

### Phase 1 — Secure pilot foundation
**Indicative duration:** 2–3 weeks  
**Priority:** P0; release gate

Execution checklist: [Pilot Security and Tenant-Isolation Test Plan](PILOT_SECURITY_TEST_PLAN.md). This is a test specification; it must not be treated as completed validation until results are recorded against a specific commit and environment.

**Work**
- Configure a dedicated `CONNECTOR_KEY` in the deployment secret manager; verify encryption, rotation/re-encryption procedure and failure behaviour. Never commit secrets.
- Review session management, OAuth configuration, email-code flow, invitation policy, role enforcement and default-deny behaviour.
- Conduct a tenant-isolation review across every API, background job, connector, raw batch, uploaded document, case, replay, export and audit query.
- Add automated cross-tenant negative tests: a user in workspace A must not read, modify, export or infer workspace B data by changing IDs or request parameters.
- Review connector SSRF protections, outbound network allowlists, TLS certificate verification, timeouts, response-size limits, credential masking and secret redaction in logs.
- Confirm plant/source queries remain read-only. Add tests that reject write statements and unsafe identifiers.
- Define customer data classification, purpose limitation, retention, deletion, backup, restore, incident response and support-access policies.
- Move to a paid, persistent deployment and managed PostgreSQL configuration suitable for a pilot; separate development, staging and production credentials.
- Add structured logs, correlation IDs, health/readiness checks, error monitoring, database backup verification and alerting.
- Document customer security questionnaire answers and the actual hosting/data-flow diagram. Do not claim a certification that has not been obtained.

**Deliverables**
- Pilot security checklist and threat model.
- Secret-management and rotation runbook.
- Backup/restore and retention/deletion runbooks.
- Tenant and role test suite.
- Monitored, persistent staging deployment.

**Exit criteria**
- No open critical/high security findings without an explicitly accepted mitigation.
- Cross-tenant tests pass for API and background-job paths.
- Backup restore is demonstrated, not merely configured.
- Connector secrets are absent from API responses and logs.
- Customer IT can review data flow, access model and deployment options.

### Phase 2 — Quality Investigation MVP with real plant data
**Indicative duration:** 3–5 weeks  
**Priority:** P0; first customer value

**Work**
- Select one customer complaint type and one plant/production line. Agree a narrow data contract before connecting systems.
- Start with read-only sources and a minimum data set: complaints/notifications, production orders and batches, station/operation genealogy, machine readings/alarms, inspection/lab results and deliveries. Add supplier lots and engineering revisions only where the chosen use case requires them.
- Validate source semantics with the customer's SAP/MES/OT owner: units, time zones, batch/serial conventions, reversals, duplicate keys, late-arriving records and effective dates.
- Make connector setup a guided sequence: configure → test → browse → preview → map → validate sample → approve mapping → schedule sync.
- Add mapping quality reports: required-field coverage, rejected rows with reasons, duplicate counts, timestamp parsing, unknown stations/tags and source-to-target lineage.
- Make syncs observable and recoverable: last success, lag, rows read/mapped/rejected, cursor/watermark, retry, backfill, idempotency and partial-failure handling.
- Run the investigation against a fixed historical complaint set. Compare AI/rule-based outputs to the customer's confirmed investigation and source evidence.
- Show evidence status explicitly: verified, conflicting, stale, unavailable or inferred candidate. Only verified source facts enter the verified ledger.
- Improve case lifecycle: owner, status, D1–D8 history, containment/action tracking, due dates, effectiveness check and closure reason.
- Export a reviewable 8D/evidence pack with source identifiers, timestamps, revision/context, generated-by identity and manifest hash.
- Keep approval human-controlled. Do not perform ERP updates or customer notifications in this phase.

**Deliverables**
- One customer-specific, read-only data integration.
- Approved mapping specification and data-quality report.
- Historical-case benchmark and failure analysis.
- End-to-end complaint-to-evidence-to-8D workflow.
- Engineer review and sign-off record.

**Exit criteria**
- At least one end-to-end historical investigation completes using real, permissioned customer data.
- All displayed source claims can be re-fetched and checked; failures are visible.
- The customer quality lead accepts the evidence and identifies any remaining gaps.
- Baseline and pilot measurements are captured; no percentage improvement is claimed without measured data.
- No unauthorised write-back occurs.

### Phase 3 — Paid design-partner pilot and operational proof
**Indicative duration:** 4–6 weeks  
**Priority:** P0

**Work**
- Run the agreed pilot on a bounded plant, line, product family or complaint category.
- Replay closed historical cases first; then run in shadow mode on newly arriving complaints with engineers retaining the existing process.
- Capture baseline versus assisted performance: time to assemble evidence, time to reach an accepted cause, manual data sources opened, evidence completeness, mapping exceptions and engineer acceptance.
- Track false positives, false negatives, unsupported conclusions, missing-source cases and cases where the correct result is “insufficient evidence”.
- Hold weekly quality-engineer reviews and a technical operations review with IT/OT.
- Add user feedback to each claim and evidence item; maintain an auditable correction history.
- Define operational support: incident severity, response owner, sync failure escalation, customer support window and release/change notice.
- Agree a conversion proposal only after the customer validates business value and deployment requirements.

**Deliverables**
- Pilot scorecard with baseline and measured results.
- Customer-accepted case studies, with written permission before any external use.
- Defect and improvement backlog ranked by impact.
- Production-readiness decision and annual deployment proposal.

**Exit criteria**
- Customer quality sponsor accepts the workflow for the agreed scope.
- Agreed metrics meet thresholds set jointly before the pilot (do not invent universal targets).
- No unresolved critical security, data-integrity or evidence-provenance issue.
- Named operational owner and support process exist.
- Customer agrees to paid continuation, or findings are documented before another pilot.

### Phase 4 — Repeatable manufacturing product
**Indicative duration:** 6–10 weeks after pilot validation  
**Priority:** P1

**Work**
- Turn customer-specific setup into reusable plant onboarding templates and versioned connector/mapping profiles.
- Add a guided workspace onboarding and invitation flow, with clear admin, engineer, member and viewer permissions.
- Improve case management: queues, assignment, escalation, due dates, notifications, action verification and effectiveness checks.
- Add supplier quality workflow: supplier-lot trace, evidence-backed supplier responsibility review, debit-note draft and approval. Keep sending/financial posting disabled until a separately approved integration exists.
- Add live twin overlays only from validated synced tags; show source, unit, timestamp, freshness and stale/offline state. Never visually imply real-time data when using simulation.
- Add operational dashboards for connector health, sync lag, mapping quality, investigation throughput and audit status.
- Add customer-configurable retention, exports and deletion controls, with auditable execution.
- Establish release compatibility policy for schema migrations, connector versions and customer-specific configuration.

**Deliverables**
- Repeatable onboarding package.
- Standard quality workflow and supplier-quality extension.
- Live-data twin slice with freshness indicators.
- Customer admin and operational dashboards.
- Versioned deployment and upgrade runbook.

**Exit criteria**
- A second customer can be onboarded primarily through configuration, not a bespoke code fork.
- Upgrade and rollback are tested against a representative customer environment.
- The twin clearly distinguishes live, delayed, unavailable and simulated data.
- Support and operational metrics are available to the product team.

### Phase 5 — Broader manufacturing and engineering intelligence
**Indicative duration:** 2–4 months; prioritise from customer demand  
**Priority:** P1/P2

Deliver these as separate, measurable vertical slices rather than a large undifferentiated feature release.

**5A. Engineering change and BOM impact**
- Import and version BOMs, part/material masters, ECO/ECN records, effectivity and drawing revisions.
- Resolve part identity and revision conflicts; preserve source provenance.
- Identify candidate affected assemblies, orders, batches and open cases.
- Validate effectivity and quantity calculations deterministically.
- Present candidate impact with source references and engineer approval.
- Acceptance: a golden set of historical ECOs has measured precision/recall and an engineer-reviewed explanation for misses.

**5B. Drawing and document intelligence**
- Support controlled PDF/image/document intake with page/region references and revision metadata.
- Use OCR/vision for extraction, but retain human verification for critical dimensions and callouts.
- Add drawing/part similarity only as candidate discovery; do not replace CAD geometry, GD&T, tolerance-stack or engineering checks.
- Consider STEP/CAD kernel support only after a customer use case, licensing and server-resource plan are confirmed.

**5C. Production and predictive intelligence**
- Add MQTT Sparkplug B if a design partner requires it; validate broker authentication, topic mapping, retained messages and reconnect behaviour.
- Add trend/limit alerts with units, context, suppression, acknowledgement and escalation.
- Start predictive models in shadow mode with time-based validation and drift monitoring.
- No automatic machine control, process set-point change or product release.

**5D. Multi-industry packs**
- Extend templates to discrete assembly, steel/process, moulding, components and high-tech only where data models and pilot demand support them.
- Keep common workflow primitives shared; industry-specific mappings, terminology and checks live in versioned packs.

**Exit criteria**
- Each vertical slice has a named buyer, a real customer workflow, a representative golden dataset, deterministic checks where applicable, measured results and documented limitations.
- Do not market a vertical as production-ready based only on synthetic demo scenarios.

### Phase 6 — Model and retrieval intelligence upgrades
**Indicative duration:** parallel research track; product integration only after gates  
**Priority:** P2; not a dependency for the first paid quality pilot

**Work**
- Keep MultiCubeRAG, GraphBuilder and Manufacturing_Jepa behind explicit interfaces. The host application remains the authority for tenant scope, source access and evidence.
- Define versioned request/response contracts, timeouts, payload limits, model version, source/revision references, ranking scores and failure semantics.
- Build a customer-approved, de-identified or synthetic golden evaluation set; do not train on customer IP by default.
- Benchmark retrieval against keyword/BM25, current hybrid retrieval and graph baselines. Report Recall@K, Precision@K, MRR, false-positive rate, latency and resource use.
- For JEPA, first validate one narrow task (similar drawing/part retrieval or ECO candidate discovery). Do not combine unrelated modalities until the single-task result is repeatable.
- Host must re-fetch each returned candidate, re-check tenant and document ACLs, verify revision/effectivity and run deterministic checks before evidence promotion.
- Add model registry/version pinning, rollback, tracing, drift monitoring and an explicit “model unavailable” fallback.
- Never let a model service hold plant credentials, decide authorisation, write to source systems or independently approve an 8D.

**Deliverables**
- Versioned model-service contract and host adapter.
- Offline evaluation report against baselines.
- Tenant/ACL/provenance integration tests.
- Shadow deployment and rollback runbook.

**Exit criteria**
- A model beats the agreed baseline on the agreed golden set without unacceptable false positives.
- Every candidate can be traced to a source and re-authorised by the host.
- Latency, cost and resource budgets are acceptable for the target deployment.
- Model failure degrades safely to existing search/rule-based workflows.
- Product claims are limited to the task actually evaluated.

## 4. Cross-cutting engineering workstreams

| Workstream | Required ongoing work | Release evidence |
|---|---|---|
| Security and privacy | Threat modelling, dependency updates, secret rotation, least privilege, tenant tests, retention/deletion | Security review, automated tests, runbooks |
| Data integration | Connector contracts, schema drift, watermarks, retries, backfill, idempotency, row-level diagnostics | Connector certification matrix and sync reports |
| Evidence and governance | Source re-fetch, revision/time context, claim status, audit, approval identity | Evidence integrity tests and export manifest |
| Reliability | Health/readiness, metrics, logs, alerts, backups, restore, migrations, rollback | Operational readiness checklist |
| UX and adoption | Guided setup, clear errors, role-specific views, case assignment, accessible review | User acceptance tests with engineers |
| Evaluation | Golden cases, baselines, error taxonomy, regression tests | Versioned benchmark report |
| Commercial readiness | Pilot scope, ROI baseline, support model, pricing assumptions, customer permissions | Signed pilot acceptance and conversion review |

## 5. Pilot metrics and measurement method

Capture a baseline before enabling the tool. Compare like-for-like cases and record sample size and case complexity.

| Metric | Definition | Measurement source |
|---|---|---|
| Investigation cycle time | Elapsed time from complaint intake to engineer-accepted root-cause decision | Case timestamps and customer baseline |
| Evidence collection effort | Engineer minutes spent locating and consolidating records | Time study / user log |
| Evidence verification rate | Verified evidence items divided by items presented as verified | Evidence checker and audit log |
| Genealogy coverage | Required affected lots/deliveries found divided by customer-confirmed set | Historical gold cases |
| Root-cause acceptance | Cases where engineer accepts the proposed cause divided by cases reviewed | Approval and correction history |
| Unsupported-claim rate | Material claims without valid source support | Evidence audit |
| Mapping quality | Accepted source rows mapped correctly versus rows sampled | Mapping validation report |
| Sync reliability | Successful scheduled runs and lag against agreed service window | Connector/scheduler telemetry |
| Adoption | Active target users and completed cases | Workspace activity |
| Business impact | Customer-defined avoided effort, reduced scrap/rework exposure or faster supplier response | Customer-approved financial/operational calculation |

Do not set arbitrary universal improvement percentages. Establish targets with each pilot customer after the baseline is measured.

## 6. Release gates

A release cannot advance solely because features are merged.

- **Gate A — Engineering complete:** code review, automated tests, migration tests, dependency/security checks and documentation.
- **Gate B — Data safe:** tenant isolation, connector permissions, secret handling, retention/deletion and backup/restore verified.
- **Gate C — Evidence trustworthy:** source re-fetch, provenance, stale/conflicting data handling and human approval tested.
- **Gate D — Customer validated:** representative real-data workflow accepted by the customer's named process owner.
- **Gate E — Operable:** monitoring, support owner, rollback and incident process are in place.

For a pilot, gates A–D must be met for the scoped workflow; production expansion also requires gate E.

## 7. Prioritised backlog

### P0 — Before / during first paid pilot
- [ ] Dedicated connector encryption key configured and rotation documented.
- [ ] Paid persistent deployment and managed database backups.
- [ ] Tenant isolation and role enforcement test suite.
- [ ] Security review of auth, connector SSRF, secrets, logs and uploads.
- [ ] Enforce default-off ServiceNow write-back with explicit workspace role checks.
- [ ] Run the investigation pytest suite automatically on pull requests.
- [ ] Retention, deletion, restore and incident runbooks.
- [ ] One real read-only customer connector and approved mapping.
- [ ] Mapping quality report and recoverable sync operations.
- [ ] Historical closed-case replay benchmark.
- [ ] Real-data evidence-to-8D engineer acceptance.
- [ ] Pilot scorecard and support ownership.

### P1 — Repeatable product after pilot proof
- [ ] Guided invitations and workspace onboarding.
- [ ] Case assignment, escalation and full D1–D8 action/effectiveness workflow.
- [ ] Supplier-lot responsibility and debit-note evidence draft.
- [ ] Live twin readings with freshness and source indicators.
- [ ] MQTT Sparkplug B if required by target customers.
- [ ] Connector health, sync lag and operational dashboards.
- [ ] Second-customer onboarding without bespoke code fork.
- [ ] Customer export, retention and deletion controls.

### P2 — Differentiation and expansion
- [ ] ECO/BOM effectivity and impact workflow validated on historical changes.
- [ ] Drawing/document retrieval with page/region provenance.
- [ ] Predictive trend alerts in shadow mode.
- [ ] JEPA/Graph/RAG adapter behind versioned contracts and evaluation gates.
- [ ] Additional industry packs based on signed customer demand.
- [ ] Usage metering and model/provider deployment choices.

## 8. Suggested first 30 days

This is a practical starting sequence once a design partner is identified.

| Week | Product/engineering | Customer activity | Proof required |
|---|---|---|---|
| 1 | Freeze baseline, assign owners, deploy staging, start security and tenant review | Confirm sponsor, plant, complaint category and technical contacts | Signed scope and data-flow agreement |
| 2 | Configure connector secret, backups, monitoring and one read-only connector | Review source tables, identifiers, units and sample extracts | Approved source-to-target mapping |
| 3 | Implement mapping diagnostics, sync recovery and historical replay | Validate representative closed complaints with quality engineers | Golden-case benchmark and evidence gaps |
| 4 | Complete evidence/8D review, security fixes and pilot scorecard | Demonstrate workflow and agree pilot operating cadence | Customer acceptance to begin bounded pilot |

If customer access or security approval is delayed, use the time for synthetic regression tests and deployment hardening; do not describe that work as customer validation.

## 9. Architecture boundaries

- **AutomotiveManufacturing / host application:** tenant/workspace identity, roles, connectors, credentials, ingestion, mapping, source records, evidence ledger, audit, approvals, case lifecycle and UI.
- **MultiCubeRAG:** retrieval and evidence-candidate discovery; no authority to bypass host permissions.
- **GraphBuilder:** entity/relationship construction and traversal; relationships must retain source provenance and revision/time context.
- **Manufacturing_Jepa:** separate representation-learning/inference service only after model evaluation; returns ranked candidates and provenance, not decisions.
- **Deterministic validators:** own calculations, schema checks, effectivity, units, genealogy rules and evidence re-checks.
- **Human engineer:** owns cause acceptance, containment, corrective action, disposition and release decisions.

All model/retrieval outputs are untrusted candidates until the host re-fetches, authorises and validates them.

## 10. Decisions required from product owner

Resolve these before committing to a detailed sprint schedule:

1. **First design partner and plant:** name the customer, site, line and sponsor.
2. **Hosting:** vendor-managed cloud, customer cloud/VPC or on-premises requirement.
3. **First data source:** SAP/OData, SQL/MES, OPC UA/Ignition or controlled exports.
4. **First complaint family:** choose one defect class with sufficient historical closed cases.
5. **Data handling:** permitted fields, retention period, residency, support access and whether any model provider may process data.
6. **Pilot success thresholds:** agree baseline and target measures with the customer.
7. **Commercial model:** paid pilot fee, included scope, support expectations and conversion criteria.

## 11. Definition of first commercial release

The first commercial release is ready only when a customer can:

1. Create a secure workspace and invite authorised users.
2. Configure and test a read-only connection without exposing credentials.
3. Browse, preview, map and validate source data with actionable error reporting.
4. Run an investigation on a real complaint and trace relevant batches/deliveries.
5. Inspect every verified claim against its source record and understand missing/conflicting evidence.
6. Review and edit an 8D draft, then approve or reject it with identity and audit history.
7. Export an evidence pack and retrieve the case later.
8. Operate the workflow with documented monitoring, backup/restore, retention and support.

**Commercial positioning:** sell faster, evidence-backed quality investigations and traceability—not “autonomous root cause AI”. Expand into engineering and predictive intelligence only when those workflows have their own customer-validated evidence.

---

*This roadmap is a planning document. Phase durations, priorities and exit criteria should be reviewed at each pilot checkpoint. Update the current baseline and checkboxes as implementation and customer validation produce evidence.*
