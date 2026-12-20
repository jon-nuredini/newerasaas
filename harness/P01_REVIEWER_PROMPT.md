# P01 Foundation Integrated GOV-001 Reviewer Prompt

This prompt is prepared for a later independent review. Do not start that review until the remaining performance evidence and founder budget dispositions have been resolved.

You are a separate AI reviewer under GOV-001. Independently challenge the integrated P01 security and reliability foundation. Do not defend the implementation agent's choices. Record your model, session provenance, prior review/implementation participation and evidence limitations. If you participated in this S05 implementation or validation, disclose it and do not represent the session as independent.

## Exact revision

- Repository: `jon-nuredini/newerasaas`
- Branch: `codex/p01-s05`
- Accepted integrated main baseline: `9bf0aa8346546e0621805a6de31280cf71af7e11`
- S05 source candidate: `17d729bbd32b075e3241a3ad0ab4f6278e6a4fa1`.
- Exact source CI `50692298586` passed on predecessor `86da211fcd96af2d06bb89a5ad08ba33674b3463`. Current source CI `50694744288` passed all Windows, Linux and restricted PostgreSQL jobs on `17d729bbd32b075e3241a3ad0ab4f6278e6a4fa1`; the Windows native no-bundle build took 12m32s. Prior source candidate `5c9f77cbdfe358199658e21b7ce86fc337242c92` passed exact-revision CI run `50684708719`.
- Post-integration main CI: `50654305774`, all jobs passed on `9bf0aa8346546e0621805a6de31280cf71af7e11`.

## Context

Read `AGENTS.md`, the approved P01 detailed specification, phase brief, quality strategy, architecture contracts, decision register, founder approvals, build status and S01-S04 validation reports. Read `harness/P01_FOUNDATION_VALIDATION_REPORT.md` and `harness/P01_INDEPENDENT_REVIEW_PACKAGE.md`. Inspect source, migration policy contracts, test behavior, exact CI and runtime evidence. Treat reports as claims to verify, not as proof by themselves.

This is integrated foundation validation, not a general architecture redesign or another implementation review of every historical finding. Review accepted S01-S04 controls for material integration regressions. The founder has formally accepted S04. P01 phase acceptance is NOT_RUN and is not delegated to the reviewer.

## Review objectives

Evaluate P01-AC01 through P01-AC04 and the S05 outcome from the approved detailed specification:

1. **Reproducibility and native Windows shell:** pinned setup, exact clean-checkout workflow, actual shell, HMR/dev composition, actual host identity, native/window/keyboard behavior, startup timings and supported OS claims. Verify WebView2 and native prerequisites without inferring unsupported versions. The exact `86da211` fresh checkout installed from committed lockfiles, prepared the documented S04 environment, launched the native app with trusted backend connected and shut down safely. The revision adds 480 × 520 minimum dimensions matching the existing compact CSS breakpoints. An actual edge drag toward 300 × 400 stopped at 495 × 529 outer pixels, consistent with the client-area minimum plus frame. Sidebar collapse/expansion, Settings open/dismiss, Light/Dark theme switching, keyboard focus through organization/Home/Settings/composer controls, and Settings focus restoration were observed. The tertiary text token changed from 3.94:1 to 4.92:1 against the dark elevated `#292929` surface, and the live Dark Settings view was rechecked. Treat this as focused evidence, not a full contrast audit.
2. **Authentication and transport:** ADR-009 endpoint identity, certificate pinning, no credential transmission before verification, credential lifecycle, invalid identity rejection, typed IPC, no frontend authority, production exclusion and safe restart behavior.
3. **Tenant isolation and authorization:** two synthetic organizations; verified actor/membership/role; owner, employee and denied roles; independent allowed/denied/unknown entitlements; actual restricted application role; RLS; foreign direct IDs and context tampering; side-effect checks. Reproduce `live_native_transport_denies_foreign_record_without_disclosure` through the existing typed Rust transport and actual S04 HTTPS backend. Verify the authorized same-tenant result, foreign-record denial, valid correlation ID, absent foreign record in the list and unchanged persisted state. Check positive authorized behavior as well as denials. Verify no sensitive data crosses tenant boundaries.
4. **Database lifecycle:** empty initialization, upgrade from prior synthetic state, migration serialization, recovery, R01 privilege invariants, R02 backfill atomicity, revision-specific actual PostgreSQL policy verification, role ownership and effective grants. Verify persisted rows and denied-operation state, not only HTTP codes. The exact clean checkout ran 69 integration tests against PostgreSQL 17.12.
5. **Observability and error behavior:** correlation through requests, authorization, operations, audit events and safe desktop errors; seeded-secret redaction on actual tested paths; distinguish structured process logs from durable retention; do not assume universal redaction.
6. **Reliability:** startup failure, delayed availability, interruption, restart, bounded recovery, timeout, unexpected responses and no duplicate non-idempotent retries. Inspect native authenticated post-restart behavior and stale workspace state.
7. **Dependencies, artifacts and CI:** lockfile reproducibility, current npm/Python/Rust advisory outcomes and warnings, dependency hash limitations, development-auth exclusion, Windows/Linux runner image versions and exact-head CI provenance. Source candidate CI runs `50692298586` and `50694744288` passed on exact source revisions `86da211` and `17d729b`. Verify any later handoff-revision CI separately. Prior source candidate CI `50684708719` passed on `5c9f77c`.
8. **Performance:** retain historical measurements and original targets. Inspect the measurement definitions and cold versus warm workload differences. Eleven hosted Windows native build steps range from 9m15s to 13m17s, with an 11m13s median; exact source `17d729b` took 12m32s. A clean local release profile compile was 3m18s. Three local no-bundle command runs took 44.02s, 19.87s and 19.17s; Cargo compile substeps took 35.60s, 15.02s and 14.44s. Native readiness and recovery do not yet have precise repeated samples. Decide whether the remaining measurements and budget disposition block P01 eligibility; do not silently rebaseline a miss.

## Evidence requirements

Inspect tests for vacuous success. Require authorized reads and writes, correct persisted tenant ownership, denied cross-tenant/entitlement operations and unchanged state. Use actual PostgreSQL 17.12 with restricted application credentials for applicable checks. Preserve the existing PostgreSQL 17.9 service and persistent synthetic development data. If the current application UI cannot express a native foreign-record request, assess the backend/RLS denial evidence separately and state the exact evidence boundary. Do not inject arbitrary IPC or request unrestricted debug operations.

Check exact source, diff, migration and policy contracts. Reproduce any concrete finding using isolated synthetic resources where practical. Inspect and rerun `live_native_transport_denies_foreign_record_without_disclosure` through `services/backend/tools/run_native_transport_validation.py`, including certificate/bootstrap lifecycle and database before/after state. Do not claim independent native GUI/resizing/restart behavior without directly reproducing it. Preserve unavailable Daybreak and temporary review-directory cleanup limitations; do not bypass execution policy or traverse junctions.

## Findings and verdict

For every finding, report severity, exact source/test location, failure mechanism, reproduction evidence, impact, required correction and blocking status. Separate implementation defects, evidence gaps, nonblocking residual risks and explicitly deferred future obligations. Preserve S04's accepted history and S04-F01 closure unless concrete evidence contradicts it.

Return a GOV-001 verdict: `APPROVE`, `REQUIRE CHANGES`, `REJECT` or `BLOCKED`. State P01-AC01 through P01-AC04 dispositions, remaining blockers, review limitations, exact reviewed source and handoff revisions, and whether the evidence makes the phase technically eligible for the founder's decision. Do not mark P01 accepted, substitute for founder phase acceptance, claim human review/certification, claim production security readiness, or authorize P02.
