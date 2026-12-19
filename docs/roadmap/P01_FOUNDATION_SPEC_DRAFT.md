# P01 Foundation - detailed specification

**Status:** Approved working baseline - founder authorization permits S01 only; later slices require separate approval  
**Owner:** Founder / implementation lead to be designated  
**Dependency:** P00 accepted with actual evidence and founder approval; detailed spec and applicable ADRs approved before any P01 implementation. Consult the build ledger for current verdict and approvals.  
**Risk:** R4 - authentication, isolation, migrations and policy boundaries.  
**Target:** Windows desktop development environment, synthetic rental and agency fixtures. Exact Windows versions, tooling versions and CI provider require approval.

## 1. Objective and hypothesis

Prove a clean, reproducible application foundation can serve two isolated organizations with independent role and subscription decisions. A cross-tenant leak, unauthorized action, unrepeatable setup or inability to migrate safely disproves readiness. EXP-001 is a disposable experiment, not the application baseline.

## 2. Scope and non-goals

In scope: minimal desktop shell, backend health and tenant-scoped read/create slice, test authentication, membership/roles, mock entitlement, PostgreSQL migrations, synthetic fixtures, audit/logging, Windows smoke checks and real CI. Out of scope: model calls, generated pages, full workflow engine, production hosting, SSO, billing integration and real customer data. No unrestricted SQL or native commands.

## 3. Proposed design and contracts

Candidate root layout: `apps/desktop/` for Tauri/React; `services/backend/` for FastAPI; `packages/contracts/` only for genuinely shared versioned schemas; `tests/` for cross-boundary tests; `docs/` for existing project records. Final layout requires founder acceptance and must preserve current documentation and experiments. S01 directory creation is authorized by the founder.

Backend is one deployment unit, with identity/session verification, authorization and tenant membership, entitlement decision, domain operations, persistence/migrations, and redacted audit modules. Dependencies point toward domain contracts, not UI or provider SDKs. Typed actor/tenant and entitlement contracts follow `docs/architecture/CORE_CONTRACTS.md`; derive tenant membership from verified server context, not client-supplied authority. Domain requests carry correlation IDs, validated inputs and safe errors.

**Test authentication proposal:** use an isolated test-only credential verifier issuing short-lived signed test sessions, configured with an ephemeral test secret outside source; middleware verifies signature, expiry, actor and membership server-side. Never accept an actor/tenant header as proof. Restrict test verifier to isolated development/test deployment and ensure it cannot be enabled silently in production. The production identity provider, session storage and hosted deployment remain open; founder and reviewer must approve the exact design before implementation. An established identity service is an alternative if test-only auth creates unacceptable risk.

**Data:** PostgreSQL with versioned forward migrations; tenant IDs and relevant uniqueness/foreign-key constraints. Test least-privileged application role and migration role separately. Tenant predicates and authorization enforced at service/data boundaries, plus database policies where selected and verified; no privileged DB test account as application role. Design upgrade and recovery for the test baseline. Tenant-scoped caches/files are out of scope unless introduced.

**Roles and subscription:** owner, employee and denied fixtures; permission decisions are independent from a server-side synthetic entitlement provider with allow, deny and unknown cases. Deny protected operations on unknown in the test scope. This is not a commercial expiration/export policy. No card data or billing.

**Desktop:** narrow IPC allowlist, no unrestricted shell/filesystem, safe credential adapter interface, explicit backend error and reconnection state. The local demo service is not production authentication or hosted deployment evidence. Native shell and actual packaged-app checks apply at the milestones required by quality strategy section 15.

**Observability:** correlation across request and audit events; record actor, tenant, action, outcome and time without secrets or unnecessary personal data. Do not permit untrusted fields to forge audit authority. No speculative tracing infrastructure.

## 4. Implementation slices - proposed, each requires authorization

| Slice | Outcome and dependencies | Acceptance |
|---|---|---|
| S01 | Pinned tooling, Windows shell, local backend health, reproducible setup and actual CI baseline; depends on approved stack, CI host and environment. | AC01, AC04 |
| S02 | Test DB, separate roles, migrations, two-tenant synthetic fixtures, verified test identity. | AC02, AC03 |
| S03 | Tenant-scoped read/create, role and independent entitlement checks with denied/unknown paths. | AC02, AC03 |
| S04 | Minimal workspace, request/audit correlation and redaction, native/network failure behavior. | AC01, AC04 |
| S05 | Clean-environment reproduction, regression, recovery drill, independent R4 review and founder phase assessment. | AC01-AC04 |

## 5. Acceptance and evidence matrix

The following preserve the P01 brief's criterion IDs and requirements. Exact procedures and budgets must be approved before readiness testing; the matrix does not weaken the brief.

| ID | Required evidence and pass rule |
|---|---|
| P01-AC01 | A clean checkout on approved Windows environment reproduces pinned setup, launches actual desktop shell and synthetic fixtures; actual CI executes baseline checks and publishes results. Record versions, commands, exit codes and CI run reference. |
| P01-AC02 | Two tenants; owner, employee and denied roles; allowed, denied and unknown entitlement cases. Direct API and ID tampering, membership removal and tenant mismatch deny access without leakage or unauthorized writes, using application DB credentials. Role and entitlement independently tested. |
| P01-AC03 | Migrate empty database and upgrade an older synthetic fixture; verify tenant/uniqueness constraints with application roles, transaction failures and recovery. Preserve migration logs and fixture versions. |
| P01-AC04 | Correlate a request and audit outcome, test denied action, redact a seeded fake secret and sensitive fields, inspect actual desktop error and restart/network behavior; no internals in user-facing errors. |

## 6. Validation, budgets and review

Apply QA-01/02/03/04/05/06/08/09/10/11/15/17/18 as applicable, E11 and desktop/entitlement policy section 15. Run static, unit, contract, real DB integration, desktop smoke and regression checks; adversarial cross-tenant/role matrices, tampered IDs, migration recovery, audit redaction and negative tests are mandatory where applicable. Assert state and forbidden effects, not just response codes. No live providers or payment calls. Existing experiment checks are historical, not P01 tests.

Canonical P01 commands, CI host, pinned versions and artifact locations do not exist yet: discover and document them during the authorized slice. Use isolated synthetic fixtures. Agree startup/resource, CI duration and recovery budgets from measured baseline **before readiness runs**; missing approved budgets or mandatory evidence block readiness. Record exact test commands, exit codes, counts, environments, revision, limitations and relevant artifacts using the existing validation template. Evidence paths and retention need authorization; no production data or secrets.

An independent technical reviewer, distinct from the implementer, reviews the threat model, actual code, tests, database application roles, failure/recovery and evidence. Under GOV-001 a separate AI session may perform internal review with provenance recorded. Founder approval follows review. An implementing AI's self-review cannot substitute. Apply `validate-build` after each implementation slice; a slice pass is not a phase pass.

## 7. Demonstration and decision

Launch the actual Windows shell and demonstrate two isolated workspaces, an allowed read/create, a foreign-tenant denial and separate entitlement denial. Show audit correlation and restart/error behavior. Phase acceptance requires all approved criteria, mandatory evidence, independent technical review and founder approval; it does not authorize a new phase, commit, deployment or production rollout.

## 8. Decisions, prerequisites and change control

| Decision | Owner / deadline |
|---|---|
| Approve P00 baseline, relevant ADRs and this spec; authorize initial slice | Founder before implementation |
| Resolve test identity, tenant enforcement design and application/migration DB roles | Founder and reviewer before affected slice |
| Select CI host/access and supported Windows/tool versions | Founder before S01 CI implementation; actual CI required for AC01 |
| Identify independent reviewer, availability and review scope | Founder before R4 readiness |
| Confirm local setup, measurable budgets and evidence storage | Implementation lead and founder before readiness testing |
| Production identity provider, hosting, billing terms, local AI transport and models | Deferred to affected phase; not represented as decided |

If evidence contradicts an approved decision, document impact and seek approval before changing the contract; revalidate affected behavior. Missing required decisions, environment, reviewer or evidence means BLOCKED, not N/A.
