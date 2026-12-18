# P01 - Secure application baseline

**Document:** CL-ROAD-P01  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P00  
**Anticipated risk:** R4 (identity, tenant isolation, migrations).

## 1. Objective

Run a minimal real application with safe company separation, repeatable local setup and test automation.

## 2. Target deliverables

- Repository scaffold, pinned dependencies, environment configuration, local development instructions and CI checks.
- Authentication, tenant membership and role enforcement; data migrations, tenant-scoped repositories and basic audit events.
- Minimal Windows desktop conversational shell, mock/test subscription entitlement boundary (no actual payments), typed API contracts, synthetic rental and agency fixtures, baseline telemetry and test harness.

## 3. Implementation scope and sequencing

- Implement one deployment unit for the backend with explicit module boundaries; use the approved ADRs rather than speculative infrastructure.
- Establish request/actor/tenant context from trusted authentication; enforce access at API and data boundaries.
- Prove create/read and denied access paths with real integration tests; document canonical test commands and CI behavior.

### Scope alignment (desktop / AI modes / subscription)

Verify actual desktop launch, safe native permissions, network error states and reproducibility. Entitlement test fixtures must not grant role privileges; no provider/pricing decision or payment integration. Apply QA section 15.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P01-AC01 | Reproducibility | A clean checkout starts the documented Windows development environment and desktop shell with pinned dependencies and synthetic fixtures; CI runs real baseline checks. |
| P01-AC02 | Isolation | At least two tenants and owner/employee/denied roles are tested using application credentials. Cross-tenant direct IDs and unauthorized actions are denied with no leakage; test role and entitlement decisions independently. |
| P01-AC03 | Data baseline | Migrations run on an empty database and upgrade the test baseline safely; required uniqueness and tenant constraints hold. |
| P01-AC04 | Observability | Correlated request/audit events exist; secrets and sensitive fields are redacted; the shell handles errors without exposing internals. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA-01/02/03/04/05/06/08/09/10/11/15/17/18 as applicable; E11 baseline. Test actual database roles, not privileged accounts. Capture setup/CI commands and migration evidence; R4 review and human approval.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Real billing, other client platforms, production hosting, complex RBAC designer, SSO, microservices, full conversational intelligence.

## 7. Demonstration and decision checkpoint

Run the application and demonstrate two isolated company workspaces.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
