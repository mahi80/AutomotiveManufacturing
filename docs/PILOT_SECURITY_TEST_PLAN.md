# Pilot Security and Tenant-Isolation Test Plan

**Status:** Implementation checklist; not evidence of completed testing.  
**Applies to:** AutomotiveManufacturing pilot foundation (Phase 1).  
**Release rule:** A checkbox may be marked complete only when the test has been executed against the current commit and its result is recorded.

## 1. Purpose and scope

This plan defines the minimum security validation required before connecting a pilot customer's manufacturing data. It focuses on tenant/workspace isolation, authentication and authorization, connector-secret handling, read-only source access, uploads/exports, background jobs and operational recovery.

It is not a penetration-test certificate, compliance attestation or substitute for a customer security review.

## 2. Test environment and evidence

Before execution:

- [ ] Record repository commit SHA, deployment version and database migration version.
- [ ] Use an isolated test environment with synthetic data only.
- [ ] Create at least two independent tenants/workspaces (A and B), each with distinct users, plants, cases, connectors, uploads and audit events.
- [ ] Create users covering every supported role; record the intended permission matrix.
- [ ] Use disposable connector credentials and synthetic source systems.
- [ ] Enable application, API, worker and connector logs; verify secrets and sensitive payloads are redacted.
- [ ] Capture test output, request IDs, timestamps and relevant log excerpts without storing passwords, tokens or customer data.

Every test result should be recorded as **Pass**, **Fail**, **Blocked** or **Not applicable**, with commit SHA and evidence reference.

## 3. Tenant-isolation negative tests (release blocker)

For each resource type, create an object in workspace B and attempt to access it while authenticated only as a workspace A user. Test both guessed identifiers and identifiers obtained legitimately within A.

| Surface | Required negative test | Expected result |
|---|---|---|
| Plants and plant configuration | Read, update and delete B plant by ID from A | Denied; no B data disclosed |
| Cases and investigations | Read, edit, replay, close or export B case from A | Denied |
| Raw batches and source records | Query B batch, row or source identifier from A | Denied |
| Connector configuration | Read, test, edit or trigger B connector from A | Denied |
| Connector credentials | Retrieve secret or secret metadata from A | Secret never returned |
| Mapping and sync state | Read or mutate B mappings, cursors or sync runs from A | Denied |
| Uploaded documents | Download, preview, process or reference B upload from A | Denied |
| Evidence and exports | Read evidence item, manifest or export belonging to B | Denied |
| Replay and evaluation | Run or inspect B replay/evaluation from A | Denied |
| Audit and activity | Query B audit history from A | Denied |
| Search and analytics | Search for B content or infer its existence through counts/facets | No cross-tenant disclosure |
| Background jobs | Submit or alter a job referencing B resources as A | Rejected before execution |
| Notifications and callbacks | Cause an A action to expose B names, IDs or payloads | No cross-tenant disclosure |

Additional checks:

- [ ] Repeat authorization checks after changing path IDs, query parameters, request bodies and nested resource IDs.
- [ ] Verify tenant scope is derived from the authenticated server-side principal, not trusted from a client-supplied tenant/workspace ID.
- [ ] Verify list, detail, aggregate, search, export and bulk endpoints enforce the same scope.
- [ ] Verify object ownership is rechecked inside background workers at execution time.
- [ ] Verify cached responses and generated download URLs cannot cross tenant boundaries.
- [ ] Verify error messages do not reveal whether another tenant's object exists.
- [ ] Verify database queries and joins cannot accidentally widen scope through a related object.

**Pass condition:** Every unauthorized request is denied, no protected data is returned or changed, and the denial is auditable without logging secrets.

## 4. Role and workflow authorization

Build an explicit permission matrix for the actual roles in the application. Do not assume that hiding a UI control is authorization.

For each role, test direct API calls for:

- [ ] Workspace and team administration.
- [ ] User invitation, role change and deactivation.
- [ ] Connector creation, credential update, test and sync execution.
- [ ] Mapping approval and sync/backfill operations.
- [ ] Case assignment, editing, closure and reopening.
- [ ] Evidence correction and source re-verification.
- [ ] 8D approval, rejection and sign-off.
- [ ] Export generation and download.
- [ ] Audit access and administrative actions.

Required invariants:

- [ ] A viewer cannot mutate records by calling an API directly.
- [ ] A member cannot grant themselves elevated roles.
- [ ] Sign-off is restricted to the designated authorised role and recorded with actor identity and timestamp.
- [ ] A user removed from a workspace loses access on subsequent requests and cannot continue through an old session or download link.
- [ ] Role changes and administrative actions are recorded in the audit trail.

## 5. Authentication and session tests

- [ ] Unauthenticated requests to protected endpoints are rejected.
- [ ] Invalid, expired, reused and tampered authentication codes/tokens are rejected.
- [ ] Login and verification endpoints have appropriate rate limits and abuse controls.
- [ ] Session expiry and logout invalidate access as designed.
- [ ] Passwords, verification codes, session tokens and OAuth secrets never appear in logs or API responses.
- [ ] Invitation tokens are single-use, expire, and are bound to the intended invitation/workspace.
- [ ] Disabled users and revoked memberships cannot authenticate into protected workspaces.
- [ ] Cookie settings, CSRF protections and CORS policy are reviewed for the actual deployment topology.
- [ ] OAuth redirect URI and state validation are tested where OAuth is enabled.

Document any authentication flow that is intentionally unavailable in the pilot.

## 6. Connector and source-system safety

### Secret management

- [ ] Production connector encryption uses a dedicated secret-manager-provided CONNECTOR_KEY; no development fallback is silently accepted in production.
- [ ] Missing or invalid key causes a safe, explicit startup/configuration failure where required.
- [ ] Key rotation procedure is tested, including re-encryption and rollback considerations.
- [ ] Ciphertext, plaintext credentials and key material are never included in API responses, exception messages or logs.
- [ ] Backups containing encrypted connector credentials are access-controlled and recoverable only with the intended key-management process.

### Network and protocol controls

- [ ] Connector destinations are validated against an allowlist or an equivalent policy appropriate to the deployment.
- [ ] Reject loopback, link-local, private and cloud metadata destinations unless explicitly required and approved for the deployment.
- [ ] Revalidate destinations after DNS resolution and redirects to reduce SSRF and DNS-rebinding risk.
- [ ] Restrict redirect count and permitted schemes; require TLS certificate verification for HTTPS.
- [ ] Apply connection/read timeouts, response-size limits and bounded retries.
- [ ] Prevent user-controlled identifiers from becoming unsafe SQL identifiers or query fragments.
- [ ] Mask credentials and sensitive connection strings in diagnostics.
- [ ] Test malformed, oversized, slow and unavailable upstream responses.

### Read-only guarantee

- [ ] Pilot database identities have only the minimum required read permissions.
- [ ] SQL connector rejects write/DDL statements and multi-statement payloads.
- [ ] SAP/OData and REST connector operations are limited to approved read methods and endpoints.
- [ ] OPC UA access uses read-only permissions and does not invoke write or control methods.
- [ ] Tests verify that failed or malicious requests cannot trigger source-system mutation.
- [ ] The product clearly labels any connector capability that is not yet certified as read-only.

- [ ] Live ServiceNow record creation is denied unless `SERVICENOW_WRITEBACK_ENABLED=1` is explicitly configured.
- [ ] When live ServiceNow write-back is enabled, only workspace admins and quality-role users may invoke it.
- [ ] The local/mock ServiceNow path is distinguishable from an external live write and cannot be mistaken for a customer-system update.

**Important:** Application-side query checks are not a substitute for read-only credentials enforced by the source system.

## 7. Upload, document and export controls

- [ ] Enforce upload size, file count and supported content-type limits.
- [ ] Do not trust filename extensions or client-supplied MIME types.
- [ ] Generate server-side storage names; prevent path traversal and overwrite attacks.
- [ ] Store uploads outside executable/static web roots and enforce tenant ownership on every retrieval.
- [ ] Scan or safely isolate untrusted files before parsing where supported by the deployment.
- [ ] Apply parser time/resource limits and handle malformed files safely.
- [ ] Verify image/document processing jobs retain tenant scope and source-file provenance.
- [ ] Export endpoints re-check authorization at generation and download time.
- [ ] Evidence packs contain only records the requesting user is authorised to access.
- [ ] Deletion covers originals, derived artifacts, indexes, cached copies and queued processing references according to the documented retention policy.

## 8. Evidence, audit and data integrity

- [ ] Every verified claim points to a source record and includes the source identity and relevant time/revision context.
- [ ] Source records are re-fetched and checked before evidence is promoted to verified status.
- [ ] Missing, stale, conflicting and unavailable source data is represented explicitly.
- [ ] Model-generated text cannot independently create a verified source fact or approve an 8D.
- [ ] Audit events record actor, action, target, timestamp and outcome for sensitive operations.
- [ ] Audit records cannot be edited or deleted through ordinary user APIs.
- [ ] Hash-chain or manifest verification detects alteration; document exactly what the hash does and does not prove.
- [ ] Failed operations do not leave partially approved cases or inconsistent evidence state.
- [ ] Concurrent updates and retries do not duplicate approvals, actions or exports.

## 9. Reliability, backup and recovery

- [ ] Liveness and readiness checks distinguish process health from dependency readiness.
- [ ] Logs include correlation/request IDs and omit secrets and unnecessary personal data.
- [ ] Connector and worker failures are observable and do not silently mark incomplete syncs as successful.
- [ ] Retries are bounded and safe; sync operations are idempotent or have documented duplicate handling.
- [ ] Database backup schedule, encryption, access controls and retention are documented.
- [ ] Restore is executed in an isolated environment and data integrity is verified.
- [ ] Recovery objectives (RPO/RTO) are agreed with the pilot customer rather than assumed.
- [ ] Incident owner, escalation route and customer notification process are documented.
- [ ] Deployment rollback and database migration recovery are rehearsed.

## 10. Suggested automated test organization

Adapt names to the repository's actual test framework and application structure; these are logical suites, not claims that such files already exist.

- test_tenant_isolation_api: cross-workspace access to every resource endpoint.
- `investigation/tests/test_tenant_isolation.py`: currently adds an integration regression for custom-plant ownership across connector, engineering-import and case-list APIs; it is a focused starting point, not complete coverage of every resource surface.
- test_tenant_isolation_workers: cross-workspace job submission and execution.
- test_role_authorization: role-by-action permission matrix.
- test_auth_sessions: expiry, revocation, invitation and abuse controls.
- test_connector_secrets: encryption, redaction, missing-key and rotation behavior.
- test_connector_read_only: reject write operations and unsafe SQL.
- test_connector_network_policy: SSRF, redirect, DNS and timeout cases.
- test_upload_isolation: file validation, storage ownership and download authorization.
- test_evidence_provenance: source re-fetch, stale/conflicting evidence and audit.
- test_backup_restore: documented restore drill and integrity verification.

Prefer parameterized tests over a small number of hand-picked endpoints. Maintain a resource inventory so newly added endpoints and workers are included in the authorization suite.

## 11. Pilot release gate

A pilot security review is ready for sign-off only when:

1. All tenant-isolation tests pass for API, background jobs, search, exports and uploads.
2. Role permissions are enforced server-side and tested with direct API requests.
3. Connector secrets are encrypted, redacted and managed outside source control.
4. Source-system access is read-only by source-system permission, not only by application convention.
5. Backup restoration has been demonstrated.
6. No unresolved critical/high finding remains without a documented, time-bounded mitigation accepted by the accountable owner.
7. The customer can review the actual data-flow diagram, access model, retention policy and support-access process.

Record the reviewer, date, commit SHA, environment and any accepted exceptions. Do not describe the application as certified, penetration-tested or production-secure unless the corresponding independent work has actually been completed.

## 12. Execution record

| Date | Commit SHA | Environment | Test suite / review | Result | Evidence / issue |
|---|---|---|---|---|---|
| 2026-12-17 | `a4e648b` | GitHub branch / CI pending | Added custom-plant cross-workspace API regression test | Not run | Workflow execution not yet observed; do not treat as passing. |


## 13. Focused code-audit findings (2026-12-18)

These are source-review findings, not executed security-test results.

### Background sync ownership

- The sync scheduler intentionally enumerates due jobs across workspaces, then sets the tenant context from each stored plant key before running the job.
- The run-status/cursor update previously matched only sync ID. It now matches both the tenant-scoped plant key and sync ID.
- The initial post-create sync-row lookups now also include the tenant-scoped plant key.
- A focused regression test was added to assert that the worker's status update includes both predicates. It has not yet been executed; do not mark it Pass until CI or a local run confirms it.

### Search, uploads and evidence exports

- Engineering search resolves the plant through the tenant-aware known() check and builds its engineering corpus through pack(p), whose cache key is the tenant-scoped plant key.
- Engineering imports, uploads, upload downloads, audit-pack source files and audit-log writes use the tenant-scoped plant key in the inspected code paths.
- These code paths have not yet received complete two-workspace negative integration coverage. Source review alone is not a release gate.

### Multi-replica scheduler coordination — unresolved reliability risk

The web application starts the sync scheduler from its startup hook when SYNC_SCHEDULER is enabled. Each application process therefore starts its own loop. There is no distributed lease or database claim/lock around a due sync row in the inspected implementation. In a deployment with multiple web replicas or workers, two processes can select and run the same due sync concurrently. This can duplicate upstream reads/raw batches and race while replacing target records. Before horizontal scaling, move scheduling to a single dedicated worker or implement an atomic distributed claim/lease with expiry, retry semantics and idempotent writes; add a multi-worker concurrency test.

### Workspace identity collision — unresolved release blocker

The current workspace derivation needs a compatibility-safe redesign before multi-customer production use:

- Public-mail workspaces are derived from only the first 30 sanitized characters of the email local part. The same local part on different public providers can therefore map to the same workspace; long local parts can also collide after truncation.
- Company workspaces are derived from only the first DNS label. Distinct domains with the same first label can map to the same workspace unless an explicit TENANT_MAP entry separates them.
- Sanitization and truncation can create additional collisions. Since the workspace key is the isolation boundary, a collision can become cross-customer data exposure, not merely a naming issue.

Do not change the derivation algorithm in place without a migration plan: existing qi_app rows, memberships/invitations, custom-plant ownership, raw-store scopes and cached references may depend on the current workspace IDs. Before production, define a canonical workspace registry with unique immutable IDs, explicit domain-to-workspace assignments, verified email membership/invitations, collision detection, and a migration that preserves ownership and encrypted connector access. Add tests proving that distinct verified organisations and distinct public-mail identities cannot resolve to the same workspace unless intentionally joined by an invitation or explicit mapping.

**Current disposition:** sync query scoping has been corrected in the PR branch; workspace identity collision remains unresolved. Neither item is a substitute for executed integration tests.
