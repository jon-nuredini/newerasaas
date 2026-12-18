# P07 - Proactive Operational Intelligence

**Document:** CL-ROAD-P07  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P06  
**Anticipated risk:** R3 (operational recommendations and jobs); R4 for new systemic authority.

## 1. Objective

Discover relevant risks and opportunities before the owner asks, without alert fatigue or unauthorized side effects.

## 2. Target deliverables

- Scheduled/event-triggered detection jobs with controlled clock, durable execution and tenant-scoped recipients.
- Finding definitions, severity, evidence, lifecycle, deduplication, suppression and freshness; briefing UI.
- Seeded positive/negative datasets for overlaps, maintenance, idle capacity, overdue invoices and healthy periods; operator feedback capture.

## 3. Implementation scope and sequencing

- Implement deterministic detectors for factual risks and distinguish forecasts or opportunity suggestions.
- Rank actionable findings, expose why each appears and resolve/suppress stale or duplicate alerts.
- Exercise worker restart, retries, changed permissions, late data and empty findings; suggestions never authorize execution.

### Scope alignment (desktop / AI modes / subscription)

Define app-open/app-closed behavior for the supported topology. Hosted scheduled checks may run when desktop is closed; on-device-only analysis requires available runtime. Test missed-run recovery, stale alerts and reopening. Do not promise always-on offline AI.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P07-AC01 | Detection | Seeded true issues are scored against known labels; precision/recall denominators, false positives, misses and critical classes are reported; agreed phase criteria are met. |
| P07-AC02 | Timeliness | Controlled-clock tests verify configured detection windows, resolved-item suppression and safe replay; no duplicate notification effect. |
| P07-AC03 | Scope | Only authorized recipients see findings; no cross-tenant leakage through queues, summaries or traces. |
| P07-AC04 | Actionability | Briefing distinguishes factual warnings and uncertain recommendations; healthy fixtures remain quiet and user feedback is captured. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA-01/02/03/04/05/06/07/08/09/10/11/14/16/18; E07/E11. Report detection measures per class and time window, not just overall average; independent review and approval.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Unsupervised corrective actions, forecasts marketed as guarantees, mass external notifications.

## 7. Demonstration and decision checkpoint

Flagship demo: morning briefing with genuine operational issues, opportunities and supported recommendations.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
