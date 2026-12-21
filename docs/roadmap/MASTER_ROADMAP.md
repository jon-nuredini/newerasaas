# Master Development Roadmap

**ID:** CL-ENG-ROAD-001  
**Version:** 0.2.0  
**Date:** 2026-12-18  
**Status:** Founder-approved working baseline; no implementation or phase certification implied  
**Scope:** New universal, adaptive, agent-native business platform.

**Execution status (2026-12-21):** The founder accepted P01 FOUNDATION within its approved scope after final separate GOV-001 APPROVE against `bc8012f33daf0f8ed19431a4a261f6fc2ff29c7a`. It was fast-forward integrated into `main` at `6a4edd37be8f264acd0a584b1b37b320db9d6740`; exact-main CI run `50831611362` passed. P02-S01 candidate `bff8421f4cc60038450400de377231dbb5cc8c71` received separate GOV-001 APPROVE and founder acceptance; exact-revision CI `50839555860` passed. The founder authorized P02-S02 on `codex/p02-intelligence`; its implementation evidence and pending gates are recorded in `harness/P02_S02_VALIDATION_REPORT.md`. P02 remains unaccepted, S02 R4 review remains pending, and no live Cloud/Local provider work is in scope yet.

## 1. Direction

Build one model-independent intelligence runtime that learns a company's approved operational context, executes authorized business operations, composes persistent interfaces and proactively identifies meaningful business risks and opportunities. Initial distribution is one Windows desktop app (working baseline); Cloud AI and Local AI and monthly recurring subscription are core product constraints. Web/mobile, additional OS rollouts, payment processor/pricing and fully offline deployment are deferred. See [product scope](../product/PRODUCT_SCOPE.md). The product is not a rental system, a chatbot wrapper or an unrestricted application generator. Rental is the first proving ground; digital agency is an early contrasting domain; retail is a third stress test.

The commercial proof is not merely that the AI creates a calendar. It is that an owner can understand why business performance changed and discover important issues before they become costly. Business Intelligence (E06) and Proactive Operational Intelligence (E07) are flagship outcomes. Prioritize their discovery early and establish them formally in P06/P07.

## 2. Planning philosophy

Ideas become clearer as we work on them. Establish authority boundaries, contracts, quality policy and the next testable increment before building. Do not pretend to know the final interface, all workflows or the best model before experiments. The roadmap defines dependency and capability milestones, not a fixed waterfall, timetable or budget commitment.

- **Experimental:** isolated, hypothesis-led, synthetic data; can be discarded. No bypass of safety boundaries.
- **Candidate:** proposed capability with approved acceptance criteria, risks, and evidence plan.
- **Established:** applicable quality gates passed, required independent review and human approval recorded, regression tests protect behavior.

A phase is a readiness boundary, not a prohibition on experimenting with later ideas. Parallel spikes may inform future specs but must not be represented as established functionality. Reopen impacted decisions and tests when evidence warrants a different design. Never silently lower acceptance criteria after failure.

## 3. Document authority

The existing [quality strategy](../quality/QUALITY_STRATEGY.md) defines mandatory quality policy, risk classes, QA IDs, golden scenarios, release gates, thresholds and verdicts. The existing [validation skill](../../.agents/skills/validate-build/SKILL.md) is the validation procedure. Use the existing [report template](../quality/VALIDATION_REPORT_TEMPLATE.md). This roadmap specifies ordering, outcomes and provisional phase scope; it does not replace those documents or grant write/deploy authority.

Product documents govern intent; approved ADRs govern architectural decisions; approved detailed phase specs govern acceptance criteria within the quality policy. Root AGENTS.md routes Codex to these sources. If instructions conflict, stop the conflicting work, surface the conflict and request an approved revision. A phase brief never overrides the quality strategy. Founder approval does not itself establish operational quality gates.

## 4. Phase map

| ID | Phase brief | Readiness dependency | Representative exit outcome (full criteria in phase brief) |
|---|---|---|---|
| P00 | [Genesis - Product and engineering preparation](phases/PHASE_00_GENESIS.md) | None | Product alignment: Founder reviews and approves product documents; they preserve universal adaptability, operational intelligence, BI and proactive intelligence. |
| P01 | [Foundation - Secure application baseline](phases/PHASE_01_FOUNDATION.md) | P00 | Reproducibility: A clean checkout starts the documented local environment with pinned dependencies and synthetic fixtures; CI runs real baseline checks. |
| P02 | [Intelligence - First end-to-end agent](phases/PHASE_02_INTELLIGENCE.md) | P01 | Real execution: Supported live Cloud AI and Local AI models select an allowed read tool, resolve dates/arguments, return accurate authorized results and leave durable business state unchanged. |
| P03 | [Creation - Generative UI and adaptive workspace](phases/PHASE_03_CREATION.md) | P02 | Creation: E04 generates a valid authorized calendar connected to seeded data; invalid definitions fail safely and do not modify the established workspace. |
| P04 | [Understanding - Business DNA and domain model](phases/PHASE_04_UNDERSTANDING.md) | P03 | Domain separation: Same runtime loads rental and agency definitions; domain entities, terms and policies remain distinct; no tenant-specific branches in core orchestration. |
| P05 | [Operations - Safe business execution](phases/PHASE_05_OPERATIONS.md) | P04 | Committed outcomes: A valid confirmed request creates exactly the expected record; no approval-required write commits early; unauthorized requests are rejected. |
| P06 | [Awareness - Evidence-backed Business Intelligence](phases/PHASE_06_AWARENESS.md) | P05 | Reconciliation: All mandatory deterministic metric tests pass against independent expectations; no material numerical discrepancies in validated reports. |
| P07 | [Foresight - Proactive Operational Intelligence](phases/PHASE_07_FORESIGHT.md) | P06 | Detection: Seeded true issues are scored against known labels; precision/recall denominators, false positives, misses and critical classes are reported; agreed phase criteria are met. |
| P08 | [Memory - Persistent company knowledge](phases/PHASE_08_MEMORY.md) | P07 | Persistence: Verified facts and permitted preferences persist across sessions and are retrieved in context with provenance. |
| P09 | [Adaptation - Workflow learning and controlled evolution](phases/PHASE_09_ADAPTATION.md) | P08 | Learning: E09 produces a reviewable proposal grounded in observed evidence, not a silently enabled automation; irrelevant or exceptional patterns are not promoted. |
| P10 | [Universality - Cross-industry validation](phases/PHASE_10_UNIVERSALITY.md) | P09 | Core reuse: Rental and agency run the relevant operational, UI, BI and proactive scenarios on the same core version; business differences are explicit domain adapters/configuration, not tenant-specific forks. |
| P11 | [Production - Controlled pilot and release readiness](phases/PHASE_11_PRODUCTION.md) | P10 | Quality: All applicable hard gates and approved pilot/release targets pass; no known S0/S1 blocking defects; mandatory evidence and independent review recorded. |

The twelve phases retain the previously discussed order and names. Core security, testing and observability begin in P01; minimal typed domain/capability contracts and memory/event prerequisites begin before the full Business DNA and memory milestones. P03 uses the P02 contracts; P04 evolves them compatibly rather than replacing the UI or agent. Early agency tests in P02-P04 challenge universality before the P10 formal validation. No phase assumes that a later milestone's production feature already exists. Windows feasibility begins in P00, the shell and test entitlement boundary in P01, dual-mode inference in P02, persistent desktop UI in P03, app-closed briefing behavior in P07, compatibility in P10, and signed distribution plus approved subscription readiness in P11. Actual billing is deferred until commercial decisions and separate authorization.

## 5. Delivery checkpoints

| Checkpoint | Evidence required | Decision |
|---|---|---|
| C0 / P00 | Reviewed preparation docs and actionable P01 spec | Authorize foundation only |
| C1 / P01-P03 | Secure tenant separation; live read-only agent; persistent generated page and sidebar | Validate the interaction model |
| C2 / P04-P05 | Two contrasting domain configurations; approved operational transactions | Validate core flexibility and safe execution |
| C3 / P06-P07 | Reconciled performance explanation and accurate proactive briefing | Validate flagship commercial value with operators |
| C4 / P08-P09 | Verified persistent knowledge and approved workflow adaptation | Validate learning without uncontrolled authority |
| C5 / P10 | Measured cross-industry reuse, task value, costs and scope limitations | Decide initial market/support scope |
| C6 / P11 | Release evidence, recovery drills, human sign-off and rollout plan | Decide whether to authorize controlled deployment |

If a checkpoint fails, fix the smallest underlying problem or revise the hypothesis through an approved ADR. Do not continue stacking features over a broken contract. A passed demonstration is not the same as a passed quality gate.

## 6. Golden scenario progression

IDs are preserved from QA strategy section 6. Each is cumulative and must remain in regression coverage after establishment. Partial milestones are not final certification of an entire scenario.

| Scenario | First scoped evidence | Full intended readiness |
|---|---|---|
| E01 Register client | P03 form draft | P05 authorized commit |
| E02 Find availability | P02 read-only | P05 transactional-domain integration |
| E03 Reserve asset | P05 | P05 |
| E04 Create calendar | P03 | P03 |
| E05 Pin calendar | P03 | P03 |
| E06 Explain revenue change | P02 sandbox spike | P06 |
| E07 Operational briefing | P02 sandbox spike | P07 |
| E08 Approved deposit policy | P04 policy schema and approval | P08 persistent application; P09 regression |
| E09 Repeated report workflow | P08 provenance/observation foundations | P09 |
| E10 Undo supported changes | P03 page version restore | P09 supported configuration/workflow restoration; irreversible actions excluded |
| E11 Foreign tenant data denial | P01 | All phases, release-level matrix P11 |
| E12 Different industry | P02 read-only agency adapter | P10 full cross-domain proof |

E04/E05 initially prove the supported UI contracts; revalidate after P04's domain configuration evolves. E06/E07 must not be deferred to the end of the project. Every phase extends the evaluation dataset and retains earlier verified tests.

## 7. Phase execution protocol

1. Review prerequisites, current ledger and applicable quality/architecture documents. Confirm the founder-approved phase spec exists; otherwise prepare it, not code.
2. Convert the brief into an implementation-ready spec using [PHASE_SPEC_TEMPLATE.md](PHASE_SPEC_TEMPLATE.md). Identify small vertical slices, contracts, measurable criteria, risk and test evidence; agree applicable thresholds and budgets before readiness testing.
3. Implement slices in scope. Validate each change against established behavior using `$validate-build` or the skill instructions directly. A coding agent does not approve its own critical work.
4. At phase exit, validate every criterion and required regression. Record exact commands, counts, trace/evidence references, limitations, independent review and human approval as required. Record overall PASS / FAIL / BLOCKED at phase level.
5. Update [BUILD_STATUS.md](../../harness/BUILD_STATUS.md) only when authorized. A pass does not authorize merge, push, deployment or starting another phase without the applicable project approval.

A missing dependency, unapproved mandatory criterion, unavailable environment or mandatory review blocks readiness. Report partial evidence honestly. Do not delete failing tests or classify missing mandatory infrastructure as N/A.

## 8. Scope and decision guardrails

The initial architecture is expected to be a modular monolith with explicit boundaries, typed tools and trusted schema-driven UI. These are proposals to validate in P00 ADRs, not preselected dependencies. Do not implement arbitrary model-generated code, SQL or database migrations. Domain-critical transactions use deterministic rules and transactional constraints. A model is never an authorization boundary. Company knowledge is isolated; observations cannot silently become policy.

Open decisions include frontend/backend details, deployment topology, schema and storage representation, model/provider selection, local inference feasibility, voice and external connectors, target launch sector, performance budgets, inference costs, privacy and domain compliance. Resolve when necessary for the next milestone, using measured evidence. Cloud and Local AI are required product modes; choose eligible models through evidence. P02 targets both live adapter paths; unavailable mandatory evidence blocks readiness unless the founder explicitly approves a revised milestone sequence (never waive dual-mode release requirement). Test local/cloud adapters against the same applicable safety criteria; report supported capabilities and limitations.

## 9. How progress is measured

Use the quality strategy's hard gates throughout and finalize its proposed quantitative targets at the relevant milestone. Track successful and authorized task outcomes, corrections, tool correctness, analytical reconciliation, proactive precision/recall and critical misses, UI functionality, cross-domain configuration effort, latency, cost per successful task, and observed operator value. Never report a metric for functionality that does not exist. Do not equate zero observed failures with proof of absolute safety.

No delivery dates are assigned yet. Estimate after measured implementation throughput. Consult the build ledger for current phase evidence, decisions and authorized scope.
