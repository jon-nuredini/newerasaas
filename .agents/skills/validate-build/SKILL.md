---
name: validate-build
description: Validate a code change, feature, build phase, pull request, model or prompt update, or release candidate for this adaptive business AI platform. Use after implementation and before declaring work complete, merging, or releasing; also use for explicit QA, regression, security, data integrity, agent evaluation, or build-readiness requests. Do not use this skill to authorize feature implementation, deployment, or unrelated refactoring.
---

# Validate build

## Objective

Produce an evidence-backed quality verdict against the repository's approved requirements. A successful compile, attractive UI, or convincing agent response is not sufficient. Validation is independent of implementation confidence.

## Required context

Resolve paths from the repository root, not the current working directory.

- Read applicable `AGENTS.md` instructions and `docs/quality/QUALITY_STRATEGY.md` (mandatory).
- Read the relevant approved phase specification, acceptance criteria, architectural decisions, and affected contracts, if present.
- Use `docs/quality/VALIDATION_REPORT_TEMPLATE.md` for the report structure.
- If the strategy or applicable acceptance criteria are missing, report the gap. Continue useful safe checks, but do not certify a phase or release without its required evidence. For a documentation-only change, validate its stated scope instead.

## Procedure

1. **Establish scope and baseline.** Identify the requested validation level (change, phase, or release), intended behavior, current revision, working-tree changes, affected modules, and known baseline failures. Inspect diffs including relevant untracked files. Never discard user changes. Identify any missing prerequisites or ambiguity affecting correctness.
2. **Classify risk.** Apply R0-R4 from the strategy; use the highest applicable risk. Map acceptance criteria and changed behavior to explicit tests. Include negative paths, regressions, and cross-module effects. For R3/R4, require independent technical review before readiness approval. Under GOV-001 a separate non-participating AI session may review internal work; record provenance and founder approval separately.
3. **Discover real commands.** Inspect manifests, lockfiles, CI workflows, test configuration and project documentation. Use the existing canonical commands and pinned tooling; do not invent scripts, test results or dependencies. Check that fixtures and environments are isolated. Do not run tests against production or use live customer data without explicit authorization and an approved procedure.
4. **Execute checks.** Run applicable static, unit, contract, integration, E2E and regression checks, plus the capability-specific checks in the strategy. Exercise the actual feature when feasible, not just mocks. For agent changes, inspect tool traces and authoritative side effects as well as responses; use repeated live-model evaluations for claims of model reliability. Report what was mocked. For UI changes, exercise actual interactions, persistence and relevant failure states; inspect browser output when available. Stop unsafe commands, not the validation process.
5. **Investigate failures.** Record commands, exit codes, counts, failure details and reproducible evidence. Distinguish product defects, baseline defects, flaky tests, and environment blockers; do not treat any required unresolved failure as a pass. Do not repeatedly rerun tests merely to obtain a green result. Never weaken, skip or remove checks to hide failures. In validation-only mode, do not edit implementation or tests. If the user has explicitly requested a fix as well, make a scoped correction, add a regression test where practical, and rerun the affected gates. Do not silently expand scope.
6. **Evaluate readiness.** Apply mandatory gates, relevant phase criteria and release thresholds. Mark checks `PASS`, `FAIL`, `BLOCKED`, `NOT_RUN` or `N/A` with reasons. Use one overall verdict: `PASS`, `FAIL`, or `BLOCKED`. `PASS` requires every applicable mandatory gate and acceptance criterion to pass and any required review to be complete. A known release-blocking defect is `FAIL`; missing mandatory evidence without a known blocking defect is `BLOCKED`. A change-level pass is not a release certification.
7. **Report and preserve evidence.** Return a concise verdict, scope, revision, risk, executed commands/results, acceptance coverage, findings with file/line references where possible, limitations, and required next actions. If authorized to write project records, use the repository's established evidence location and the report template. Otherwise return the report in the response. Redact secrets and sensitive data. Identify any external approval still required. Do not merge, push, deploy or change phase status without explicit authorization.

## Non-negotiable checks

- No cross-tenant exposure, unauthorized action, unsafe execution or critical data corruption.
- Every critical amount, metric, reservation, or other transactional invariant is independently verified by deterministic logic and tests.
- Every generated UI and tool operation is constrained by trusted schemas, policy enforcement and approved capabilities.
- Every material BI claim is grounded in traceable data; proactive findings are assessed for missed events and false alarms.
- For desktop, inference-mode or entitlement changes, apply quality strategy section 15; distinguish actual packaged-app and live-provider evidence from browser checks/mocks. Do not use real payments or unauthorized paid model calls.
- Every learning or policy update respects provenance, authority, scope, approval and reversibility.
- No claim of completeness based on unexecuted checks, fabricated results, or the implementing agent's self-assessment alone.

## When development evolves

Treat approved requirements as the current baseline, not immutable product truth. If experimentation reveals a better design, report the evidence and recommend a documented change to the applicable specification or decision. Do not silently change acceptance criteria. Revalidate affected contracts and regressions after an approved revision. Keep experiments isolated from established capabilities until their promotion gates pass.
