# P11 - Controlled pilot and release readiness

**Document:** CL-ROAD-P11  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P10  
**Anticipated risk:** R4 (release, recovery, security and operational readiness).

## 1. Objective

Prepare a production-capable baseline and obtain explicit approval for a controlled customer rollout, not automatic public deployment.

## 2. Target deliverables

- Signed Windows installer/update pipeline and approved subscription entitlement/billing readiness for commercial release; production-like staging, secure deployment configuration, secrets management, monitoring, SLOs/budgets, incident and rollback/roll-forward runbooks.
- Backup/restore evidence, migration rehearsals, capacity and inference economics, data retention/export/deletion requirements and privacy review for approved scope.
- Release candidate validation report, final support matrix, pilot onboarding/support procedure, rollout plan and human sign-off.

## 3. Implementation scope and sequencing

- Run full applicable deterministic and live AI suites, independent security and recovery review, and controlled load tests; test actual deployment configuration.
- Finalize quality targets and service budgets before the readiness run; address S0/S1 blockers and document approved lower-risk residual issues.
- Use limited rollout with health checks, stop/rollback conditions and monitoring; actual deploy requires separate explicit approval.

### Scope alignment (desktop / AI modes / subscription)

Apply quality strategy section 15. Verify signed package/update integrity, installer/recovery and supported Windows matrix. Commercial release requires approved monthly subscription lifecycle, provider sandbox evidence and entitlement enforcement; provider selection/pricing are separate founder decisions. If missing, commercial readiness is BLOCKED; a noncommercial pilot can be separately scoped and approved, not represented as a paid launch. No live payment or deploy without explicit approval.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P11-AC01 | Quality | All applicable hard gates and approved pilot/release targets pass; no known S0/S1 blocking defects; mandatory evidence and independent review recorded. |
| P11-AC02 | Resilience | Real restore, safe migration/roll-forward, failure handling and incident response drills pass agreed recovery and performance budgets. |
| P11-AC03 | Security and privacy | Isolation, authorization, injection, secret handling and production-role tests pass; deployment and privacy obligations reviewed for actual pilot scope. |
| P11-AC04 | Release readiness | Founder approves release candidate, supported Windows/capability/model/domain matrix, dual-mode and recurring subscription readiness, monitored rollout and stop criteria; no deployment implied by the validation verdict. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

Full applicable QA-01 through QA-18; E01-E12 and domain equivalents; quality strategy section 10 hard gates and approved targets, 100+ distinct core agent scenarios planning baseline with repeated live trials and separate adversarial/holdout sets. R4 independent review and human approval required.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Live payments without separate approval, other platforms, automatic public launch, blanket legal/regulatory certification, all-industry support and uncontrolled scaling.

## 7. Demonstration and decision checkpoint

Produce a release-level verdict; deploy only with separate authorization and an approved rollout plan.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
