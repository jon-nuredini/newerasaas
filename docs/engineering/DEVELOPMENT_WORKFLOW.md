# Development workflow | CL-ENG-002

## Operating loop
1. **Orient:** Read AGENTS, current ledger, relevant product and approved technical docs. Identify scope, phase, prerequisites and existing state. Read-only first session ends with an orientation report, not a build.
2. **Specify:** Use the phase brief and [phase template](../roadmap/PHASE_SPEC_TEMPLATE.md) to prepare implementation slices, contract changes, acceptance mapping, risk, evidence and recovery. Resolve only decisions needed for the next step. Founder approves before implementation.
3. **Experiment if necessary:** Form a falsifiable hypothesis; define smallest safe spike, synthetic data, budget and success/failure criteria. Obtain approval for execution. Keep experiments separate from established code; do not claim mock results are live integration.
4. **Implement:** Work a single authorized slice. Write tests for meaningful behavior, implement actual vertical paths, keep changes reviewable. Stop affected work on unsafe assumptions or blockers; report findings rather than expanding scope.
5. **Validate:** Apply [quality strategy](../quality/QUALITY_STRATEGY.md) and [validation skill](../../.agents/skills/validate-build/SKILL.md). Execute actual tests and report PASS/FAIL/BLOCKED; record limitations and independent review where required. Fix approved defects and rerun affected checks, without weakening tests.
6. **Review:** Demonstrate working outcome, report differences from spec and material decisions, collect founder review. If evidence disproves design, propose revision or ADR; update and revalidate after approval.
7. **Record:** With approval, save report using [template](../quality/VALIDATION_REPORT_TEMPLATE.md) under `harness/validation-reports/`, update [ledger](../../harness/BUILD_STATUS.md) with evidence and next authorized slice. Commit/merge/deploy only when separately authorized.

## State and planning rules
Experimental -> Candidate -> Established. A phase brief is a planning envelope, not a coding instruction. A candidate has approved scope and measurable criteria. Established requires applicable gates, required reviews and approval. Exploratory later-phase work may inform design when explicitly approved, but does not certify that later phase. A phase pass never authorizes the next phase automatically.

Use this record for every authorized slice: ID, phase, objective, scope/non-goals, risk, acceptance IDs, proposed edits, tests, actual outcomes, limitations, approvals and follow-up. Keep phase exit evidence separate from change-level evidence. Preserve failed runs and meaningful changes to specifications. Avoid endless planning; progress is measured by verified user outcomes, not documentation volume.

## Session handoff
At the end of work report files changed, relevant commands and results, current verdict, remaining risks, questions/decisions and next proposed action. If approved, persist this in project records so a new Codex conversation can recover context without relying on chat history. Do not auto-update phase status. A new conversation should read the ledger, AGENTS, relevant approved spec and decision records first.

## Quality cadence
Use inexpensive deterministic checks locally and on each change, relevant integration/E2E/AI checks in CI, extended repeated live-model/adversarial checks on a scheduled or candidate basis, and release-level full applicable gates. Actual commands, environments and budgets must be discovered/approved as the repo develops. No CI or scheduled automation exists today. No paid provider calls without approval.
