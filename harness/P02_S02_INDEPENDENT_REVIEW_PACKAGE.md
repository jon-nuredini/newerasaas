# P02-S02 Independent Review Package

## Review status

Source candidate: `057a21937e63a9b82b5ac0f596a10b7101aa3fe1` (focused F01/F02 remediation).

Handoff revision: documentation-only descendant of the source candidate; verify the exact published branch head before review.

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

The validation report records a full local backend run of 118 passed on PostgreSQL 17.12, a final focused 50-test run, frontend 14 passed, Rust 16 passed with one existing ignored opt-in test, frontend build success and `npm audit` with zero vulnerabilities. Confirm exact-revision CI independently before relying on these results. The test suite includes successful authorized reads for both tenants and both domains, persisted-state checks, foreign-ID non-disclosure, role/entitlement denial, malformed and unsupported proposal denial, direct and indirect injection, database-enforced read-only operations, cancellation/timeout, late result discard, redacted diagnostics, and production archive inspection.

These are implementation-session results until reproduced or otherwise independently assessed. Source CI `50914942563` passed all three jobs against original implementation candidate `b896dc56b539e30a9cc183d7fa6b07cfaed88767`; prior handoff CI `50919413270` passed all jobs against documentation commit `963e22df3f4b964dbbdb50bf5d2ca0a41f2d7903`. New F01/F02 revisions `2c53173ed3516be12798045e052529f738256333`, `08dfab00c2f26b219122dc595ee97faf36ce8ea8`, and `057a21937e63a9b82b5ac0f596a10b7101aa3fe1` require exact-revision CI; results from earlier candidates do not validate the final source. Local revalidation on final source: focused suite 57 passed; full backend suite 125 passed on PostgreSQL 17.12, with one existing Starlette/httpx deprecation warning. The existing CI coverage includes Windows native build, artifact exclusion, Linux frontend/Rust/advisory checks and restricted-role PostgreSQL integration. GitHub emits the existing Node.js 20 action deprecation warning for checkout@v4 and setup-python@v5, which run on Node.js 24. The original independent findings remain blocking until the final correction is independently verified.

F01 reproduction against `963e22d`: a cancellation-resistant adapter stayed pending at 80 ms despite a 25 ms stream deadline. F02 reproduction against `963e22d`: a denied scenario with a declared unsupported argument assertion and incomplete trace returned `passed=True`. The implementation-session corrections and evidence are recorded in the validation report. These reproductions and correction tests are not independent review evidence. The scripted provider remains deterministic and fake; no live Cloud/Local model quality, routing, cost, latency or hardware compatibility is established.

## Required reviewer outcome

Return an explicit GOV-001 verdict: APPROVE, REQUIRE CHANGES, REJECT or BLOCKED. For each finding, provide severity, source location, concrete failure mechanism, reproducible evidence, impact, minimum correction and blocking status. Disclose reviewer session/model provenance, prior participation and limits. Do not mark S02 accepted, authorize S03, claim human certification or represent deterministic tests as live AI evidence.

### Required focused re-review of P02-S02-F01 and P02-S02-F02

- F01: independently inspect the cancellation-resistant adapter path, bounded cleanup and iterator closure, unfinished-task capacity accounting, capacity exhaustion, correlation cleanup, late exception handling and no late tool dispatch. Reproduce timeout and explicit cancellation with deterministic synchronization. Confirm eventual task completion frees capacity and a healthy later run succeeds.
- F02: independently inspect scenario assertions against `EvaluationEvidence`. Challenge missing/invalid/unsupported evidence, tool argument phase mismatches, authorization grants/denials, unauthorized execution, prohibited effects, state digests, timing, tenant/domain scope and trusted run/correlation mapping. Confirm no scenario can pass from terminal status alone or from an incomplete trace.
- Verify the 22 cataloged scenario assertion shapes are either evaluated or explicitly non-passing as missing/unsupported. Do not count them as live model trials.
- Confirm previous S01/S02 evidence and the separate implementation/review/founder acceptance boundaries remain accurate.
