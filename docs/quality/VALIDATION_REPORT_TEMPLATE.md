# Build Validation Report

> Template only. Replace placeholders with observed evidence; do not mark a check passed without execution or review evidence. Remove rows only when irrelevant and explain scope exclusions. Never include secrets or sensitive customer data.

## 1. Decision

- **Verdict:** PASS / FAIL / BLOCKED
- **Validation level:** Change / Phase / Release
- **Date/time and environment:**
- **Revision / branch / dirty state:**
- **Scope / phase / requirements references:**
- **Risk:** R0 / R1 / R2 / R3 / R4 (rationale)
- **Summary:**

## 2. Acceptance criteria

| Criterion ID / reference | Expected outcome | Test or evidence | Status |
|---|---|---|---|
| | | | NOT_RUN |

## 3. Executed checks

| Check ID | Exact command or review procedure | Exit code / result counts | Status | Evidence / reason |
|---|---|---|---|---|
| | | | NOT_RUN | |

Statuses: PASS, FAIL, BLOCKED, NOT_RUN, N/A. For failures, include reproduction and distinguish known baseline failures, new regressions and environment problems. For N/A, explain why the check is outside scope. List any mocks, skipped checks, unavailable services and untested environments.

## 4. Capability-specific evidence (if applicable)

- **AI:** Dataset/version, model/provider/version, configuration, prompt/tool schema versions, trials, outcomes and denominators, per-slice failures, trace/state evidence, uncertainty, latency/cost, mocked vs live behavior.
- **Business intelligence:** Source/fixture, metric definition, reconciliation, comparison periods, chart checks, grounding and uncertainty.
- **Proactive intelligence:** Event definitions, clock/window, seeded truth, TP/FP/FN, precision/recall, critical misses, freshness and notification behavior.
- **Generative UI:** Schema/binding validation, actual interactions, persistence, access controls, responsive/accessibility checks and fallback.
- **Security/data:** Roles and tenants tested, forbidden effects, concurrency/idempotency, recovery, redacted evidence.
- **Desktop / modes / subscription:** Windows version and shell/package, native permissions, install/update/recovery evidence as applicable, local/cloud model and routing evidence, entitlement fixture or approved billing sandbox, unsupported environments.
- **Learning:** Provenance, authority, conflicting/obsolete information, policy promotion and rollback.

## 5. Findings

| ID | Severity | Location | Expected vs actual / reproduction | Evidence | Owner / next action |
|---|---|---|---|---|---|
| | | | | | |

## 6. Decisions, limitations and residual risk

- Baseline issues:
- Mandatory evidence still missing:
- Nonmandatory exceptions (owner, reason, mitigation, expiry):
- Proposed specification or architecture changes (not automatically adopted):
- Impact on established behavior:
- Recovery or rollback readiness:

## 7. Approval and next action

- Implementer:
- Validator:
- Independent reviewer (required for R3/R4):
- Human approval reference, if required:
- Definition of Done: satisfied / not satisfied (explain)
- Next action:

**PASS does not authorize merge, push or deployment.** Those actions follow the approved repository and release process. A scoped pass is not a release certification.
