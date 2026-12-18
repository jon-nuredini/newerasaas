# P09 - Workflow learning and controlled evolution

**Document:** CL-ROAD-P09  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P08  
**Anticipated risk:** R4 (learning and automation authority).

## 1. Objective

Convert recurring business patterns into proposed improvements and authorized reusable workflows, with evidence and safe rollback.

## 2. Target deliverables

- Workflow observation/event model, pattern candidate generation, confidence/evidence and explicit owner review.
- Versioned workflow definitions, dry-run/preview, approved triggers and scoped execution with pause/disable and audit.
- Adaptive workspace suggestions and configuration changes, evaluation cases for one-off exceptions, drift and conflicting rules.

## 3. Implementation scope and sequencing

- Discover a recurring reporting or operational process using seeded historical events; do not automatically treat frequency as policy.
- Propose a workflow and explain its basis; simulate it, obtain bound approval, activate and monitor it within a declared scope.
- Test scheduler retry, permissions changing after approval, disabled workflows, drift and compensation limits.

### Scope alignment (desktop / AI modes / subscription)

Automation execution must respect current role and entitlement boundaries even when run in background. No silent external side effects or hybrid routing.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P09-AC01 | Learning | E09 produces a reviewable proposal grounded in observed evidence, not a silently enabled automation; irrelevant or exceptional patterns are not promoted. |
| P09-AC02 | Execution | Only approved versions run under current authorization; dry-run results, retry and idempotency behavior are verified with real sandbox state. |
| P09-AC03 | Control | Owner can inspect, pause, revise or restore supported configurations; invalidated approval prevents execution; prior external effects are not misrepresented as reversible. |
| P09-AC04 | Adaptation quality | Evaluation distinguishes correct pattern discovery, false proposals, policy conflicts and actual workflow outcomes; thresholds agreed before readiness. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA-01/02/03/04/05/06/07/08/09/10/11/12/13/16/18; E08/E09/E10/E11. R4 review and approval; prohibit unsafe self-modification.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Unbounded self-improvement, autonomous code deployment, silent policy edits, unsupervised high-impact actions.

## 7. Demonstration and decision checkpoint

Demo: the platform notices a repeated workflow, proposes automation, simulates it, and runs only after approval.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
