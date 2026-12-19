# Detailed Phase Specification - PXX

> Template. A phase brief establishes direction, not authorization to implement. Replace placeholders with concrete decisions before requesting approval. Do not duplicate the quality policy.

**Phase / brief link:**  
**Version / date:**  
**Status:** Draft / Approved / Superseded  
**Owner / approval reference:**  
**Prerequisite phase verdicts and evidence:**  
**Risk classification:** R0-R4 or documentation-only, with rationale  
**Target environment and supported domain/provider scope:**

## 1. Objective and hypothesis

Define the business/user outcome, why this increment matters and what evidence could disprove the approach.

## 2. Scope and non-goals

Specify included and excluded work. Distinguish sandbox experiments, candidate capability and established behavior. Name explicit dependencies, assumptions and blockers.

## 3. Design and contracts

Reference product requirements, ADRs, module boundaries and versioned contracts. State data models, permitted tools, authorization, UI bindings, audit/privacy and migration behavior as applicable. Describe meaningful alternatives and decision rationale. Avoid invented APIs or commands.

## 4. Implementation slices

| Slice | Outcome | Dependencies | Deliverables | Acceptance IDs |
|---|---|---|---|---|
| PXX-S01 | | | | |

Each slice should deliver a small testable outcome. Identify how existing behavior remains compatible and how to recover on failure.

## 5. Acceptance and evidence matrix

Preserve brief criterion IDs; add subcriteria if necessary. Any revised criterion requires documented approval before readiness testing.

| Criterion ID | Observable expected outcome | Test ID / procedure | Fixture / environment | Required threshold / pass rule |
|---|---|---|---|---|
| PXX-AC01 | | | | |

Include negative paths, denied actions, regression, concurrency/retry/recovery and actual state checks as applicable. For AI, define model/version, scenario version, languages, trial count, expected trace/state, forbidden effects, denominator and scoring method. Separate mocked and live checks. Define performance, cost and recovery budgets applicable to this phase; reference quality strategy section 10 rather than silently inventing or relaxing targets.

## 6. Validation plan

- Applicable QA IDs and risk-specific checks from [QUALITY_STRATEGY.md](../quality/QUALITY_STRATEGY.md):
- Existing canonical commands (discover from actual repository; list missing commands as planned):
- Golden scenarios / holdout / adversarial coverage:
- Prior capabilities requiring regression:
- Independent technical reviewer and founder approval required (see GOV-001):
- Evidence location and redaction policy:
- Recovery procedure and unresolved blockers:

## 7. Demonstration and decision

Describe the end-to-end demonstration, measurable outcome, founder/operator review and what would cause a redesign. Use the existing validation skill and report template at exit. Record phase-level verdict and approval in the build ledger only when authorized. A scoped change pass does not certify the phase or authorize deployment.

## 8. Open decisions and change control

| Decision / unknown | Owner | Resolution trigger | Evidence / ADR reference |
|---|---|---|---|
| | | | |

Record changes to approved criteria/contracts, rationale, impact and revalidation. Keep historical evidence intact.
