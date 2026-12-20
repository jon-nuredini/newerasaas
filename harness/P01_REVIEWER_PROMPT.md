# P01 Foundation Integrated GOV-001 Reviewer Prompt

You are a separate AI reviewer under GOV-001. Independently challenge the integrated P01 security and reliability foundation. Do not defend the implementation agent's choices. Record your model, session provenance, prior review/implementation participation and evidence limitations. If you participated in this S05 implementation or validation, disclose it and do not represent the session as independent.

## Exact revision

- Repository: `jon-nuredini/newerasaas`
- Branch: `codex/p01-s05`
- Accepted integrated main baseline: `9bf0aa8346546e0621805a6de31280cf71af7e11`
- S05 evidence candidate: `b09ec89fbdb4f739fd23bc849eebcf2dd19c3bb3`.
- S05 CI run: `50661736967`, all jobs passed on the exact evidence candidate. Verify workflow details and ancestry before review.
- Post-integration main CI: `50654305774`, all jobs passed on `9bf0aa8346546e0621805a6de31280cf71af7e11`.

## Context

Read `AGENTS.md`, the approved P01 detailed specification, phase brief, quality strategy, architecture contracts, decision register, founder approvals, build status and S01-S04 validation reports. Read `harness/P01_FOUNDATION_VALIDATION_REPORT.md` and `harness/P01_INDEPENDENT_REVIEW_PACKAGE.md`. Inspect source, migration policy contracts, test behavior, exact CI and runtime evidence. Treat reports as claims to verify, not as proof by themselves.

This is integrated foundation validation, not a general architecture redesign or another implementation review of every historical finding. Review accepted S01-S04 controls for material integration regressions. The founder has formally accepted S04. P01 phase acceptance is NOT_RUN and is not delegated to the reviewer.

## Review objectives

Evaluate P01-AC01 through P01-AC04 and the S05 outcome from the approved detailed specification:

1. **Reproducibility and native Windows shell:** pinned setup, exact clean-checkout workflow, actual shell, HMR/dev composition, actual host identity, native/window/keyboard behavior, startup timings and supported OS claims. Verify WebView2 and native prerequisites without inferring unsupported versions. Specifically challenge the unresolved edge-resize/minimum-size, full keyboard/focus and contrast-focused dark-theme evidence. The implementation session's CUA tooling could not drag beyond screenshot-region bounds; treat native resize behavior as inconclusive unless independently observed.
2. **Authentication and transport:** ADR-009 endpoint identity, certificate pinning, no credential transmission before verification, credential lifecycle, invalid identity rejection, typed IPC, no frontend authority, production exclusion and safe restart behavior.
3. **Tenant isolation and authorization:** two synthetic organizations; verified actor/membership/role; owner, employee and denied roles; independent allowed/denied/unknown entitlements; actual restricted application role; RLS; foreign direct IDs and context tampering; side-effect checks. Reproduce `live_native_transport_denies_foreign_record_without_disclosure` through the existing typed Rust transport and actual S04 HTTPS backend. Verify the authorized same-tenant result, foreign-record denial, valid correlation ID, absent foreign record in the list and unchanged persisted state. Check positive authorized behavior as well as denials. Verify no sensitive data crosses tenant boundaries.
4. **Database lifecycle:** empty initialization, upgrade from prior synthetic state, migration serialization, recovery, R01 privilege invariants, R02 backfill atomicity, revision-specific actual PostgreSQL policy verification, role ownership and effective grants. Verify persisted rows and denied-operation state, not only HTTP codes.
5. **Observability and error behavior:** correlation through requests, authorization, operations, audit events and safe desktop errors; seeded-secret redaction on actual tested paths; distinguish structured process logs from durable retention; do not assume universal redaction.
6. **Reliability:** startup failure, delayed availability, interruption, restart, bounded recovery, timeout, unexpected responses and no duplicate non-idempotent retries. Inspect native authenticated post-restart behavior and stale workspace state.
7. **Dependencies, artifacts and CI:** lockfile reproducibility, current npm/Python/Rust advisory outcomes and warnings, dependency hash limitations, development-auth exclusion, Windows/Linux runner image versions and exact-head CI provenance.
8. **Performance:** retain historical measurements and original targets. Inspect the measurement definitions and cold versus warm workload differences. Decide whether missing budget approval blocks P01 eligibility; do not silently rebaseline a miss.

## Evidence requirements

Inspect tests for vacuous success. Require authorized reads and writes, correct persisted tenant ownership, denied cross-tenant/entitlement operations and unchanged state. Use actual PostgreSQL 17.12 with restricted application credentials for applicable checks. Preserve the existing PostgreSQL 17.9 service and persistent synthetic development data. If the current application UI cannot express a native foreign-record request, assess the backend/RLS denial evidence separately and state the exact evidence boundary. Do not inject arbitrary IPC or request unrestricted debug operations.

Check exact source, diff, migration and policy contracts. Reproduce any concrete finding using isolated synthetic resources where practical. Inspect and rerun `live_native_transport_denies_foreign_record_without_disclosure` through `services/backend/tools/run_native_transport_validation.py`, including certificate/bootstrap lifecycle and database before/after state. Do not claim independent native GUI/resizing/restart behavior without directly reproducing it. Preserve unavailable Daybreak and temporary review-directory cleanup limitations; do not bypass execution policy or traverse junctions.

## Findings and verdict

For every finding, report severity, exact source/test location, failure mechanism, reproduction evidence, impact, required correction and blocking status. Separate implementation defects, evidence gaps, nonblocking residual risks and explicitly deferred future obligations. Preserve S04's accepted history and S04-F01 closure unless concrete evidence contradicts it.

Return a GOV-001 verdict: `APPROVE`, `REQUIRE CHANGES`, `REJECT` or `BLOCKED`. State P01-AC01 through P01-AC04 dispositions, remaining blockers, review limitations, exact reviewed source and handoff revisions, and whether the evidence makes the phase technically eligible for the founder's decision. Do not mark P01 accepted, substitute for founder phase acceptance, claim human review/certification, claim production security readiness, or authorize P02.
