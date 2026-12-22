# P02 INTELLIGENCE / S02
## FOCUSED INDEPENDENT GOV-001 IMPLEMENTATION REVIEW

Act as a separate AI technical reviewer. Do not defend or implement the S02 solution. The implementation session must not conduct or claim this review.

### Exact candidate

Repository: `jon-nuredini/newerasaas`

Branch: `codex/p02-intelligence`

Accepted main: `b46273c3054ca89a228429cea5947929c2a25c8b`

S01 accepted candidate: `bff8421f4cc60038450400de377231dbb5cc8c71`

S02 original source: `b896dc56b539e30a9cc183d7fa6b07cfaed88767`.

F01/F02 remediation source: `2c53173ed3516be12798045e052529f738256333`.

S02 handoff revision: the documentation-only descendant at the published branch head; verify its exact hash and clean remote state before review.

Prior source CI `50914942563` and prior handoff CI `50919413270` passed on their recorded revisions. The F01/F02 remediation candidate still requires exact-revision CI. Verify current branch head, remote state and completed CI for both the remediation source and final handoff before reviewing.

Verify branch, ancestry, clean state, remote revision and CI revision yourself. Do not infer them from the handoff.

### Reviewer provenance

Disclose model/product, available model/build and session identifiers, whether you participated in S01 review, and confirm that you did not participate in S02 implementation, tests or remediation. Unknown provenance must be stated as unavailable. A session that participated in S02 implementation is not independent.

### Required context

Read the founder S02 directive, `docs/roadmap/P02_INTELLIGENCE_SPEC.md`, `docs/decisions/ADR-010-intelligence-contracts.md`, `docs/quality/QUALITY_STRATEGY.md`, `harness/FOUNDER_APPROVALS.md`, `harness/P02_S01_VALIDATION_REPORT.md`, `harness/P02_S02_VALIDATION_REPORT.md`, this package, and applicable P01 security/authorization decisions.

Inspect the exact source diff against the accepted S01 candidate and actual tests, production artifact and CI evidence.

### Challenge areas

1. Stream lifecycle: malformed events, first event, run/provider/model identity, ordering, sequence, terminal uniqueness, no post-terminal data, interruption, incomplete tool proposals, cancellation and timeout.
2. Trusted identity/correlation: actor and requested organization source, run-to-correlation mapping, provider override attempts, concurrent run isolation, cleanup on all exits and capacity exhaustion.
3. Tool authority: registration ownership, schema/version validation, unknown tools, database-enforced read-only transactions, arguments, result schema/size, direct and indirect prompt injection, no arbitrary SQL/commands and no authority inferred from model output.
4. P01 controls: real restricted application DB role, active membership and execution-time role/entitlement checks, tenant predicates, RLS, foreign identifier behavior, persisted state after denial, and whether authorization can change between check and read.
5. Execution bounds: model/tool loops, calls, repeats, duration, input/context/output/event/result size, concurrency, cancellation propagation, worker-thread limitation and late-result suppression.
6. Routing/capabilities: unknown/unsupported capability handling and Local-only rejection without Cloud/fake fallback.
7. Diagnostics: useful authoritative metadata, correlation, redaction and absence of prompt/tool data/secrets.
8. Production package: engine modules included as intended, fake providers, test-only routes, credentials and scenario/evaluation assets excluded; no accidental production authentication or route.
9. Evaluation integrity: inspect tests for vacuous reject-all success, mocked authorization, missing positive controls, unobserved effects and claims that catalog entries equal executed trials.
10. Regressions to accepted S01/P01 contracts and the precise S02 scope.
11. F01 reproduction and fix: cancellation-resistant async iterator, bounded cleanup, task containment capacity, safe exhaustion, late events/results/exceptions, correlation cleanup, one terminal result, and recovery after unfinished work completes.
12. F02 reproduction and fix: all declared evaluation assertions, trusted run/correlation and authorization evidence, proposed/validated/dispatched argument consistency, prohibited effects, persisted state snapshots, elapsed-time bounds, unsupported/malformed inputs and fail-closed outcome semantics.

Use actual PostgreSQL 17.12 and restricted application credentials where practical. Reproduce positive reads for both tenants/domains and state-preserving denials. Do not modify tracked files, commit, push, merge or begin S03.

### Final response

Report exact reviewed revisions, provenance, test commands/results, concrete findings with severity and source locations, residual risks, evidence limitations and one verdict: **APPROVE**, **REQUIRE CHANGES**, **REJECT** or **BLOCKED**. Distinguish deterministic fake execution from live AI. Do not mark S02 formally accepted; founder acceptance remains separate after review.
