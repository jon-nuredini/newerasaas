# P02-S02 Independent Review Package

## Review status

Source candidate: `b896dc56b539e30a9cc183d7fa6b07cfaed88767`.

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

These are implementation-session results until reproduced or otherwise independently assessed. Exact-head CI run `50914942563` completed successfully against source candidate `b896dc56b539e30a9cc183d7fa6b07cfaed88767`: Windows `checks`, Linux `desktop-linux`, and `postgres-security` all passed. Windows included the native Tauri build, production artifact exclusion check and backend suite; Linux included frontend and Rust tests/builds, npm and Cargo advisory checks, and production artifact exclusion; PostgreSQL CI used restricted application roles and ran the P01 foundation validation plus locked dependency advisory checks. GitHub emitted the existing Node.js 20 action deprecation warning for `actions/checkout@v4` and `actions/setup-python@v5`, which ran on Node.js 24. Tool execution uses PostgreSQL `SET TRANSACTION READ ONLY` in addition to the registry's read-only metadata; the regression suite attempts a write from a deliberately misregistered handler and verifies no state change. The scripted provider is deterministic and fake. It does not establish live Cloud/Local model quality, routing, cost, latency or hardware compatibility.

## Required reviewer outcome

Return an explicit GOV-001 verdict: APPROVE, REQUIRE CHANGES, REJECT or BLOCKED. For each finding, provide severity, source location, concrete failure mechanism, reproducible evidence, impact, minimum correction and blocking status. Disclose reviewer session/model provenance, prior participation and limits. Do not mark S02 accepted, authorize S03, claim human certification or represent deterministic tests as live AI evidence.
