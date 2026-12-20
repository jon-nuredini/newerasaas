# P01 Foundation Integrated Review Package

## Purpose and boundary

This package supports the required separate GOV-001 R4 review of the integrated P01 foundation. It is not a phase acceptance, production certification or implementation authorization. The implementation/validation session prepared this package and must not be treated as the independent reviewer.

## Exact baseline and slice history

| Item | Accepted revision / evidence |
|---|---|
| Main baseline before S04 | `de28c17184bc042c1a98159170403b0d4251de18` |
| Integrated S04 source | `21004bbdf7746fbb198eed3129de09fccc4765a4` |
| S04 certificate correction | `ceee611325d5e8209a9530812bee6efdf0f32923` |
| S04 final review handoff | `e47e5af6650ed0e277a8d10b1940869247b861e0` |
| Integrated S04 main revision | `9bf0aa8346546e0621805a6de31280cf71af7e11` |
| S04 exact-candidate CI | `50650391612` |
| Post-integration main CI | `50654305774`, all jobs passed on `9bf0aa8346546e0621805a6de31280cf71af7e11` |
| S01 | Source `1ee71f19eef9ab45a9802812e69cc2630910ccc4`; acceptance documentation `397d075c0932dd57d1f1077f0a99c42f8380a8fd` |
| S02 | Accepted source `db2a8c35ec227a9c84c20f97f21559003300d991`; accepted review handoff `12f21f8c2373242e7bc98f4675ec2e3206258035` |
| S03 | Accepted source/tests `6d7e8af97c3028fe0dd2b450f15eb553e03c1495`; accepted review handoff `e795a6742bf58cdd663d6a2916b89f40b55136d5`; integration point `50b633dfe962b74564d279a2414629ef4d851490` |
| S05 validation evidence candidate | `b09ec89fbdb4f739fd23bc849eebcf2dd19c3bb3`, a documentation-only candidate based on integrated source `9bf0aa8346546e0621805a6de31280cf71af7e11`. |
| S05 candidate CI | `50661736967`, all Windows, Linux and restricted PostgreSQL jobs passed on `b09ec89fbdb4f739fd23bc849eebcf2dd19c3bb3`. |

S04 is founder-accepted within scope with GOV-001 APPROVE, zero blocking/new findings and S04-F01 VERIFIED CLOSED. Reviewer provenance: separate AI session, prior S02/S03 review participation, no S04 implementation participation, exact model/session IDs unavailable. That historical reviewer was not the S04 implementer. S05 validation evidence is from the current implementation/validation session and is not independent phase review.

## Governing requirements and existing records

Read `AGENTS.md`, `docs/quality/QUALITY_STRATEGY.md`, `docs/architecture/CORE_CONTRACTS.md`, `docs/decisions/DECISION_REGISTER.md`, ADR-001 through ADR-009 as relevant, `docs/roadmap/P01_FOUNDATION_SPEC_DRAFT.md`, `docs/roadmap/phases/PHASE_01_FOUNDATION.md`, `harness/FOUNDER_APPROVALS.md`, `harness/BUILD_STATUS.md`, and the S01-S04 validation reports. Treat the detailed P01 spec's S05 and P01-AC01 through P01-AC04 as the approved baseline. Review the evidence report `harness/P01_FOUNDATION_VALIDATION_REPORT.md` and this prompt, but verify every material claim against source, tests, runtime artifacts and CI.

## Evidence inventory

- Real PostgreSQL 17.12 integration: 69 tests passed locally with restricted application credentials and in the PostgreSQL CI job. The exact workflow uses an isolated, digest-pinned database. A fresh clone of the b09 source installed from lockfiles and reran the 69-test suite.
- Frontend: 14 tests passed; Vite/TypeScript production build passed.
- Native Rust: 16 default tests passed; one opt-in real-backend integration test passed through the existing typed transport. A fresh checkout completed the Windows no-bundle release build and four native artifact exclusion checks.
- Advisories: npm audit found zero vulnerabilities; pip-audit found no known vulnerabilities and warned that pinned packages have no distribution hashes; cargo audit completed successfully. The audit-tool install emitted yanked-transitive-package warnings.
- Native development flow: actual Tauri operations read and created synthetic records in both organizations; entitlement requests were denied with safe correlation references. Direct database inspection matched persisted values to each organization ID.
- Recovery: a verified S04 HTTPS backend child was interrupted and automatically restarted on loopback. A measured listener recovery was 4.623 seconds; subsequent native reads retained the same session and correct tenant data.
- CI: post-integration main run `50654305774` passed on `9bf0aa8346546e0621805a6de31280cf71af7e11`. Final S05 handoff run `50661736967` passed on the exact evidence candidate `b09ec89fbdb4f739fd23bc849eebcf2dd19c3bb3`: Windows Server 2025 image `20261213.340.1`, Ubuntu 24.04.5 image `20261129.29.1`, and restricted PostgreSQL job. All used runner `2.338.2`.
- The user-facing native entitlement denial was observed. The test-only Rust integration `live_native_transport_denies_foreign_record_without_disclosure` now exercises a direct foreign record ID through the existing typed transport against the actual S04 HTTPS backend. A same-tenant read succeeds; the foreign read is denied with a valid correlation ID; the list excludes the foreign ID; and an admin-side persisted-record snapshot is unchanged. It is not a new IPC command and remains outside production builds.
- A clean checkout at the b09 candidate completed `npm ci`, Python locked dependency installation, documented S04 preparation/provisioning, and native `npm run dev:s04`. The real Foundation window showed backend connected and the conversation-first home. Safe supervisor shutdown left PostgreSQL and its volume running. The current primary native window is again live on Vite HMR, with backend connected, the V2 home visible, sidebar open and composer empty; Settings and Light/Dark selection were exercised. CUA cannot drag to points outside its captured window bounds, so resize and minimum-size behavior remain inconclusive. Full keyboard/focus traversal and contrast-focused dark-theme inspection remain unverified.
- Local host identity is Windows 11 Pro, 26H2, build 26300, UBR 10253, x64, with WebView2 Evergreen Runtime `159.0.4402.72`. Registry `ProductName=Windows 10 Pro` conflicts with CIM caption and EditionID, so the discrepancy is recorded rather than silently discarded.
- P01 performance misses remain. The native startup timing definitions are inconsistent/undocumented, and the Windows cold native CI build exceeded the four-minute provisional target. The report preserves old measures and proposes separate budgets for founder approval.
- Manual native edge resizing, minimum-size behavior, a full native keyboard path, contrast-focused dark-mode inspection, installer validation, repeated performance samples, and independent P01 review are not claimed as completed.

## Residual obligations

Production authentication/credential lifecycle, durable audit retention, future agent execution authorization, distribution hash integrity, same-user/privileged-process/OS compromise limits, unavailable supplementary Daybreak evidence, safe temporary review-directory cleanup and performance-gate approval remain documented. The reviewer must identify which are P01 blockers under the approved specification and avoid turning deferred obligations into invented requirements.

The overall status is BLOCKED for phase readiness; individual criteria and tests are reported separately. P01 remains unaccepted. No P02 work is authorized.
