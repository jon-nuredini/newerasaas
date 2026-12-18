# P06 - Evidence-backed Business Intelligence

**Document:** CL-ROAD-P06  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P05  
**Anticipated risk:** R3 (financial/operational analytics); R4 for systemic policy or data changes.

## 1. Objective

Deliver the first flagship commercial capability: owners ask business questions and receive reliable calculations, visualizations, explanations and qualified recommendations.

## 2. Target deliverables

- Metric catalog and deterministic authorized analytics service, with units, time range, accounting basis, filters and evidence lineage.
- Reference ledgers and independently calculated expected results; rental and agency performance fixtures.
- Interactive charts, comparisons, driver analysis and clear separation of observed facts, hypotheses and recommendations.

## 3. Implementation scope and sequencing

- Implement E06 with fixed clock, partial periods, refunds, missing data, currency precision and zero denominators.
- Compare seeded drivers and misleading correlations; model consumes verified aggregates rather than inventing numbers.
- Provide drill-down or source references subject to permissions; measure operator comprehension and time against manual analysis.

### Scope alignment (desktop / AI modes / subscription)

Deterministic metrics must reconcile independently of model choice; compare supported local/cloud explanations against identical evidence. Avoid unsupported causal claims.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P06-AC01 | Reconciliation | All mandatory deterministic metric tests pass against independent expectations; no material numerical discrepancies in validated reports. |
| P06-AC02 | Comparability | Period, basis, units and completeness are visible; revenue, profit and cash flow are not confused; insufficient evidence is explicitly acknowledged. |
| P06-AC03 | Grounding | Material claims map to permitted evidence; unsupported causation is rejected; chart values and filters reconcile to the same calculation. |
| P06-AC04 | Business value | An owner can understand a planted performance change and identify an actionable next step in rental and at least one contrasting metric scenario; observations are recorded, not assumed. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA-01/02/03/04/05/06/07/08/09/10/12/14/15/16; E06 and E11. Golden data, traces, chart evidence and independent review mandatory; finalize phase targets before evaluation.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Full accounting/tax system, speculative causal inference, arbitrary model-generated SQL, guarantees of increased revenue.

## 7. Demonstration and decision checkpoint

Flagship demo: Why did we make less money this month? Show reconciled metrics, chart, drivers and evidence.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
