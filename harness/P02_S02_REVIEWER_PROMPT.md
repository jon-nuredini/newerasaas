# P02 INTELLIGENCE / S02
## FOCUSED INDEPENDENT GOV-001 IMPLEMENTATION REVIEW

Act as a separate AI technical reviewer. Do not defend or implement the S02 solution. The implementation session must not conduct or claim this review.

### Exact candidate

Repository: `jon-nuredini/newerasaas`

Branch: `codex/p02-intelligence`

Accepted main: `b46273c3054ca89a228429cea5947929c2a25c8b`

S01 accepted candidate: `bff8421f4cc60038450400de377231dbb5cc8c71`

S02 original source: `b896dc56b539e30a9cc183d7fa6b07cfaed88767`.

Targeted F01 cleanup remediation source: `b6ac59b4cde29d1f281341133000b103b7cf1d02`.

S02 handoff revision: the documentation-only descendant at the published branch head; verify its exact hash, clean remote state and completed exact-revision CI before review.

Prior source CI `50914942563` and handoff CI `50919413270` passed on their recorded revisions. CI `51079388798` passed on previous handoff `895c028d397ea570f26737eac88afdf6172d4522`, before the current F01 correction. Verify current branch head, remote state and completed exact-revision CI for the final handoff before review.

Latest independent dispositions reported by the founder: P02-S02-F02 `VERIFIED CLOSED`; S01 trusted execution correlation `VERIFIED CLOSED`; P02-S02-F01 and S01 stream lifecycle integrity `REQUIRE CHANGES`. The independent review was a separate GOV-001 session, but exact model/build/session identifiers and prior participation details were not supplied. Treat them as unavailable, not inferred. Do not reopen F02 or trusted correlation absent concrete regression evidence.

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
9. Preservation check only: confirm the cleanup correction did not regress the prior VERIFIED CLOSED evaluation-integrity controls. Do not reopen F02 without concrete regression evidence.
10. Regressions to accepted S01/P01 contracts and the precise S02 scope.
11. Focused F01 correction: reproduce the shared-generation race against `895c028d397ea570f26737eac88afdf6172d4522`, where A contains resistant retrieval and independently active B terminates on malformed input. Verify B's generator finalizer executes on the current source.
12. Execution-local cleanup ownership: inspect retrieval, logical termination, deferred `aclose()`, cleanup initiation/completion and atomic capacity transfer. Verify no concurrent `__anext__()`/`aclose()`, double cleanup/release, capacity gap, late event authority or tool dispatch. Exercise timeout and explicit cancellation, stalled retrieval and cleanup, late retrieval completion, capacity exhaustion/recovery, correlation cleanup and exact-revision CI.
13. Preserve prior closure: F02 and S01 trusted execution correlation are `VERIFIED CLOSED` under the founder-reported prior independent dispositions. Do not repeat the F02 review unless a concrete regression is found. S01 stream lifecycle integrity remains under focused F01 re-verification.

Use actual PostgreSQL 17.12 and restricted application credentials where practical. Reproduce positive reads for both tenants/domains and state-preserving denials. Do not modify tracked files, commit, push, merge or begin S03.

### Final response

Report exact reviewed revisions, provenance, focused test commands/results, concrete F01 findings with source locations, residual risks and one verdict: **APPROVE**, **REQUIRE CHANGES**, **REJECT** or **BLOCKED**. Confirm whether the correction closes P02-S02-F01 and the related S01 stream lifecycle obligation. Preserve F02 and trusted correlation as `VERIFIED CLOSED` absent a concrete regression. Distinguish deterministic fake execution from live AI. Do not mark S02 formally accepted; founder acceptance remains separate after review.
