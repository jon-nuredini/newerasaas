# Repository operating instructions

## Engineering language policy
Use clear, professional English for all engineering communication and artifacts, including visible reasoning and progress updates, technical analysis and explanations, final responses, project documentation, architecture decision records, implementation plans, code comments and identifiers, test descriptions, validation reports, and commit messages. This policy does not restrict application localization or multilingual AI capabilities.

## Task completion protocol
- Maintain an explicit execution checklist for the authorized task and track actual completion and evidence.
- Continue through recoverable engineering failures and complete independently executable authorized work.
- Distinguish unfinished work from external blockers; request founder assistance only when necessary.
- Preserve actual validation evidence and report incomplete work honestly when execution or environment limits prevent completion.
- Never bypass approval or security boundaries.

## Mission and current state
Build a universal adaptive AI business operating system: conversational operations, persistent generative UI, company-specific knowledge and workflow learning, evidence-backed Business Intelligence and Proactive Operational Intelligence. One initial desktop app, Windows working baseline, Cloud AI and Local AI, monthly subscription. Rental is a reference domain, not the product. P01-S01 is founder-authorized after P00 readiness; consult `harness/BUILD_STATUS.md`.

## Read the right sources
- For first orientation read `README.md`, `FIRST_PROMPT.md`, all product docs, engineering docs, architecture docs, decision register, quality strategy, both repository skills and validation report template, master roadmap, all phase briefs, phase template, P01 draft and build ledger. Report any missing/unreadable file. In later tasks read relevant sections and current approved specifications; avoid loading unrelated material.
- Product intent/scope lives in `docs/product/`. The decision register identifies confirmed constraints versus proposals; approved ADRs govern technical choices. The roadmap describes sequencing; approved detailed phase specs govern scope and acceptance. `docs/quality/QUALITY_STRATEGY.md` governs quality gates. The skill provides procedure, not approval. The ledger records state, not authority to work.
- This file routes work and sets operating boundaries. A conflict between sources is not permission to choose silently: identify it, pause affected work, and obtain an explicit resolution. A newer proposal does not override an approved decision. Never override security or authorization boundaries to meet a deadline.

## Working rules
- First session is read-only orientation. No scaffolding, install, file edits, network/provider calls, Git initialization, commits, external accounts, secrets, or deployments during it. Read-only inspection is allowed. Never claim files were read or checks run if not.
- Later, implement only the founder-authorized slice of an approved phase spec. Ask for authorization before changing scope, starting another phase, modifying approved contracts, destructive commands, spending money or external side effects. Do not commit/push/deploy without explicit authorization. Preserve existing user changes.
- Keep provider, business logic, UI, native shell and billing boundaries separate. Enforce tenant isolation, authorization and deterministic transactions independently of model output. Treat AI-generated definitions and imported content as untrusted. Never execute arbitrary generated code/SQL or let the model change its own permissions. No silent cloud fallback from Local AI.
- Prefer simple, testable architecture, typed/versioned contracts, narrow tools, feature slices and small changes. Do not install speculative infrastructure or implement deferred features. Discover actual dependencies, APIs and commands; pin dependencies when approved. No secrets in code, fixtures, prompts or logs.
- Learn during development: isolate experiments, record hypotheses/results, propose ADR changes and revalidate affected behavior. Do not protect a flawed solution for the sake of a plan. Never silently change acceptance criteria or remove failing tests to obtain a pass.

## Verification and completion
- After every implementation invoke repository skill `$validate-build` (or follow `.agents/skills/validate-build/SKILL.md` directly if discovery is unavailable). Apply the risk-based strategy and applicable phase criteria; record actual evidence and a PASS/FAIL/BLOCKED verdict. No fabricated commands, results, coverage or claims. Missing mandatory evidence blocks readiness. R3/R4 require independent technical review and founder approval as defined in the quality strategy and GOV-001 in harness/FOUNDER_APPROVALS.md. A separated AI session may perform internal technical review with recorded provenance; the implementer cannot approve its own work.
- A successful change-level validation is not phase approval. Report limitations, untested cases, blockers, decisions and proposed next step. Update project records only when authorized; never silently mark a phase complete. No rollout based only on a model's self-review.
