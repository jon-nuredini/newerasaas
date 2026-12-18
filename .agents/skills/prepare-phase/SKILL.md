---
name: prepare-phase
description: Prepare a scoped implementation plan for a project phase or slice after reviewing dependencies, architecture, risk and quality gates. Use for phase planning only, not to authorize coding or deployment.
---

# Prepare phase
Read root AGENTS, the current ledger, applicable product/decision docs, master roadmap and target phase brief, phase template and quality strategy. Identify actual prerequisite evidence and approvals, current repo state and relevant contracts. If required prerequisites are missing, report BLOCKED readiness and propose the smallest resolution. Distinguish confirmed constraints, proposals and deferred decisions. Prepare a draft spec using `docs/roadmap/PHASE_SPEC_TEMPLATE.md`: scope and non-goals, small vertical slices, acceptance ID mapping, risk, actual/planned tests and evidence, budgets, failure and recovery, independent review and approval. Keep hypotheses and experiments explicit. Never invent commands, metrics, implementation or approvals. Return draft and recommendation; write files only if authorized. Do not start coding, install, commit, deploy or advance phase automatically. After implementation use `validate-build`.
