# P02-S02 Independent Review Package

## Review status

Source candidate: `b6ac59b4cde29d1f281341133000b103b7cf1d02` (targeted F01 iterator-cleanup remediation).

Handoff revision: documentation-only descendant of the source candidate; verify exact published branch head and exact-revision CI before review.

Branch: `codex/p02-intelligence`

Accepted main baseline: `b46273c3054ca89a228429cea5947929c2a25c8b`.

S01 accepted candidate: `bff8421f4cc60038450400de377231dbb5cc8c71`.

S01 source: `305284e58dc4d8f7fd4818bf6536e7d31fe01bbc`.

S01 exact-revision CI: `50839555860`, three jobs passed. Separate GOV-001 S01 review verdict APPROVE; 12 focused independent contract/adapter tests passed. The reviewer did not participate in S01 implementation. Exact model/build and session identifiers were unavailable; previous P01 review participation was not established in the provided provenance.

## Scope and governing requirements

Review the S02 implementation against the founder-authorized directive, `docs/roadmap/P02_INTELLIGENCE_SPEC.md`, `docs/decisions/ADR-010-intelligence-contracts.md`, P01 authorization and security contracts, and `docs/quality/QUALITY_STRATEGY.md`.

S02 is R4 because it defines model-generated tool proposal handling and crosses existing identity, tenant, entitlement and database enforcement. S01 is founder accepted within its slice scope; P02/S02 are not accepted. No live model execution is claimed.

## Changed modules to inspect

- `services/backend/intelligence/stream_validation.py`: event schema and lifecycle checks before downstream action.
- `services/backend/intelligence/orchestrator.py`: run lifecycle, bounded model loop, capability/routing checks, safe terminal semantics and correlation mapping.
- `services/backend/intelligence/tools.py`: trusted registry, input/result validation and P01 execution-time authorization.
- `services/backend/intelligence/business_tools.py`: synthetic rental and agency read-only tools and tenant predicates.
- `services/backend/s02/database.py`: backward-compatible opt-in read-only request transaction used by model-invoked tools; default P01 transaction behavior is unchanged.
- `services/backend/intelligence/observability.py`: structured diagnostic schema and redaction boundary.
- `services/backend/intelligence/evaluation.py` and `services/backend/tests/evaluations/s02_scenarios.json`: trajectory evaluation structures and versioned scenarios.
- `services/backend/s02/api.py`: optional entitlement name extension with existing default behavior.
- `services/backend/tools/build_production.py` and `tests/test_s02_artifact.py`: production source allowlist and test/evaluation exclusion assertions.
- S01 contract and deterministic adapter changes, orchestration tests, and `tools/run_local_validation.py` selector support.

Read actual source and exact diff, not only this summary or the validation report.

## Intended evidence

The current targeted validation report records 60 focused S01/S02/artifact tests and 128 full backend tests passed on PostgreSQL 17.12. Existing unchanged evidence includes frontend 14 passed, Rust 16 passed with one pre-existing ignored opt-in test, frontend production build success and `npm audit` with zero vulnerabilities. Confirm the final handoff's exact-revision CI independently before relying on CI evidence. The backend suite includes authorized reads for both tenants and domains, persisted-state checks, foreign-ID non-disclosure, role/entitlement denial, malformed/unsupported proposal denial, injection attempts, PostgreSQL read-only enforcement, cancellation/timeout, late-result discard, redacted diagnostics, artifact inspection and the new F01 cleanup interleavings.

These are implementation-session results until reproduced or otherwise independently assessed. Source CI `50914942563` passed all three jobs against original implementation candidate `b896dc56b539e30a9cc183d7fa6b07cfaed88767`; handoff CI `50919413270` passed all jobs against `963e22df3f4b964dbbdb50bf5d2ca0a41f2d7903`. Prior remediation CI `51079388798` passed all three jobs against prior handoff `895c028d397ea570f26737eac88afdf6172d4522`; it predates this cleanup correction. The current source `b6ac59b4cde29d1f281341133000b103b7cf1d02` and final documentation handoff require exact-revision CI. Local revalidation of this correction: focused S01/S02/artifact suite 60 passed; full backend suite 128 passed on PostgreSQL 17.12, with one existing Starlette/httpx deprecation warning. The CI workflow covers Windows native build, artifact exclusion, Linux frontend/Rust/advisory checks and restricted-role PostgreSQL integration. GitHub reports existing Node.js 20 action-runtime deprecation warnings for checkout/setup actions running on Node.js 24. S02 acceptance remains pending.

Previous baseline reproductions remain preserved in the validation report: F01 deadline cancellation resistance and F02 vacuous evaluation. The latest independent review, as reported by the founder, returned F02 `VERIFIED CLOSED` and the S01 trusted execution correlation obligation `VERIFIED CLOSED`; it returned F01 and the S01 stream lifecycle obligation `REQUIRE CHANGES` due to a cross-run cleanup race. The reviewer was a separate GOV-001 session per the founder's disposition, but exact model/build/session identifiers and prior participation details were not supplied and are unavailable, not inferred. This implementation session does not claim independent verification. The scripted provider remains deterministic and fake; no live Cloud/Local model quality, routing, cost, latency or hardware compatibility is established.

## Required reviewer outcome

Return an explicit GOV-001 verdict: APPROVE, REQUIRE CHANGES, REJECT or BLOCKED. For each finding, provide severity, source location, concrete failure mechanism, reproducible evidence, impact, minimum correction and blocking status. Disclose reviewer session/model provenance, prior participation and limits. Do not mark S02 accepted, authorize S03, claim human certification or represent deterministic tests as live AI evidence.

### Latest independent dispositions

| Finding or obligation | Latest independent disposition | Current implementation status |
|---|---|---|
| P02-S02-F01 | REQUIRE CHANGES | Targeted correction at `b6ac59b4cde29d1f281341133000b103b7cf1d02`; pending independent verification. |
| P02-S02-F02 | VERIFIED CLOSED | Preserve prior closure; this correction does not modify evaluation code. |
| S01 trusted execution correlation | VERIFIED CLOSED | Preserve prior closure; no correlation regression identified. |
| S01 stream lifecycle integrity | REQUIRE CHANGES | Addressed by current F01 cleanup correction; pending independent verification. |

### Required focused re-review of P02-S02-F01

- Reproduce the shared-generation race from reviewed candidate `895c028d397ea570f26737eac88afdf6172d4522`: A contains resistant retrieval; independently active B receives a malformed event; verify B's iterator finalizer runs.
- Inspect execution-local ownership for retrieval, logical termination, deferred iterator close, cleanup completion and capacity reservation/release. Confirm no unsafe concurrent `__anext__()`/`aclose()`, duplicate close, capacity gap or late authority restoration.
- Exercise timeout and explicit cancellation interleavings, deferred cleanup after retrieval completion, cancellation-resistant cleanup, exhaustion/recovery, late events/exceptions, correlation cleanup and no late tool dispatch. Confirm the final handoff's exact-revision CI.
- Do not reopen F02 or the trusted correlation closure without concrete regression evidence. Preserve their independent dispositions as recorded above.
- Return a focused GOV-001 verdict and report reviewer provenance, prior participation and unavailable identifiers accurately. Do not accept S02 or authorize S03.
