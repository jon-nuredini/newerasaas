# P10 - Cross-industry validation

**Document:** CL-ROAD-P10  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P09  
**Anticipated risk:** R4 if shared contracts change; assess individual pilot changes by risk.

## 1. Objective

Prove the core can support fundamentally different businesses and that configuration/adaptation costs are economically plausible.

## 2. Target deliverables

- Full rental and agency reference deployments; retail as a third stress-test domain; capability support matrix and documented domain extensions.
- Cross-domain evaluation results, onboarding/configuration effort, cost/latency, usability and pilot feedback.
- Compatibility matrix for supported Cloud/Local models, Windows desktop environments and languages; prioritized gaps and narrowed initial commercial scope.

## 3. Implementation scope and sequencing

- Run the same core golden suites across supported domains, including domain-specific invariants and unsupported-request behavior.
- Record setup time, changes in core vs adapter/configuration, manual mapping and custom implementation effort.
- Conduct controlled operator testing with approved data; compare meaningful tasks to conventional workflows and refine product scope.

### Scope alignment (desktop / AI modes / subscription)

Test real supported Windows shell and both inference modes across reference domains; measure limits, cost and hardware, not all-platform support.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P10-AC01 | Core reuse | Rental and agency run the relevant operational, UI, BI and proactive scenarios on the same core version; business differences are explicit domain adapters/configuration, not tenant-specific forks. |
| P10-AC02 | Boundaries | Retail stress test exposes limitations; unsupported operations fail safely. Any core changes are approved ADRs with compatibility and regression evidence. |
| P10-AC03 | Pilot evidence | Onboarding effort, task success/time, correction burden, insight usefulness and inference costs are measured; limitations and sample size disclosed. |
| P10-AC04 | Readiness | Define supported launch scope (desktop environments and both AI modes) and finalize applicable pilot/release targets based on evidence before P11; no claim of support for all industries. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

All applicable QA categories; E01-E12 as applicable to each domain with equivalent domain cases; live-provider and holdout evaluations; independent review for R3/R4 changes. Compare results with quality strategy section 10 and document limitations.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Universal support for every industry, industry-specific compliance without assessment, marketplace, enterprise scale claims.

## 7. Demonstration and decision checkpoint

Demonstrate two different business environments from one runtime and quantify how much work is needed to adapt it.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
