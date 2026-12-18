# P03 - Generative UI and adaptive workspace

**Document:** CL-ROAD-P03  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P02  
**Anticipated risk:** R3 planning baseline; R4 if shared authorization or runtime authority changes.

## 1. Objective

Make intelligence the interface: the agent composes trusted interactive UI and creates a persistent workspace page without generating executable frontend code.

## 2. Target deliverables

- Versioned UI definition, trusted component registry, renderer, typed action bindings and explicit data-source registry.
- Page registry, scoped sidebar/pinning state, configuration versions, preview and rollback.
- Initial components for forms, tables, charts, calendar and useful empty/error/loading states.

## 3. Implementation scope and sequencing

- Render form and calendar definitions in chat and as persistent pages; begin with the narrow typed contracts from P02.
- Support preview, authorized save, pin, reopen and restore; keep generated UI responsive and keyboard usable.
- Validate bounds, unknown components, strings, malicious bindings and stale permissions; use the agency adapter for a second persistent view.

### Scope alignment (desktop / AI modes / subscription)

Exercise actual Windows desktop interactions and restart persistence, sidebar scope and native permission boundaries. Browser-only tests do not certify the desktop shell.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P03-AC01 | Creation | E04 generates a valid authorized calendar connected to seeded data; invalid definitions fail safely and do not modify the established workspace. |
| P03-AC02 | Persistence | E05 saves and pins the correct page at intended user/workspace scope; refresh, sign-out/in and permission changes behave correctly. |
| P03-AC03 | Interaction | Supported controls execute registered typed actions only; forms can collect validated drafts without committing records yet. |
| P03-AC04 | Recovery and quality | Restore a prior page version; test keyboard, responsive layout, inaccessible bindings, errors and repeated model generation against an agreed phase budget. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA-01/02/03/04/05/06/07/08/09/11/12/15/16/17/18; E01 draft only, E04/E05, E10 configuration subset, E11. R3 independent review/approval, escalate when systemic.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Runtime code generation, arbitrary layout scripts, domain-specific hardcoded app builder, full CRUD and production financial charts.

## 7. Demonstration and decision checkpoint

Demo: ask for a calendar, create and pin it, log in again and open the same functional page.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
