# P05 - Safe business execution

**Document:** CL-ROAD-P05  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P04  
**Anticipated risk:** R4 (tool authority and critical writes); individual changes may be R2/R3.

## 1. Objective

Let users complete meaningful work through conversation while deterministic services enforce business rules and permissions.

## 2. Target deliverables

- Typed command tools and domain services for customer registration, asset availability, reservations and a contrasting agency workflow.
- Approval binding, transaction constraints, idempotency, optimistic/concurrent state protection and audit records.
- User-visible previews, confirmation, cancellation and explicit uncertain-outcome handling; draft document generation if supported.

## 3. Implementation scope and sequencing

- Complete E01-E03 from natural-language input through real committed state or safe refusal.
- Use exact actor/tenant/action/argument/expiry approval checks, recheck permissions and business state on execution.
- Define compensating actions for supported changes; do not promise undo of externally executed effects.

### Scope alignment (desktop / AI modes / subscription)

Apply authoritative subscription entitlements and role policy to supported business actions; no model permission to modify billing or grant access.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P05-AC01 | Committed outcomes | A valid confirmed request creates exactly the expected record; no approval-required write commits early; unauthorized requests are rejected. |
| P05-AC02 | Business invariants | Overlapping reservations, unavailable assets, duplicate retries and stale confirmations cannot create invalid state; real concurrency tests verify this. |
| P05-AC03 | Failure handling | Timeouts and partial failure do not falsely report success; replay is safe or reconciled; audit links the operation to its authorization. |
| P05-AC04 | Cross-domain behavior | Agency workflow executes via the same command interface and policy enforcement with explicit domain rules and tests. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA-01/02/03/04/05/06/07/08/09/10/11/12/13/18; E01/E02/E03, E08 if active policy writes in scope, E10 supported changes, E11. R4 review and human approval.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Autonomous external communications/payments, regulated workflows, uncontrolled financial execution, full document signing.

## 7. Demonstration and decision checkpoint

Demo: register a customer, find availability and confirm a single valid reservation; race two requests and prove only permitted state commits.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
