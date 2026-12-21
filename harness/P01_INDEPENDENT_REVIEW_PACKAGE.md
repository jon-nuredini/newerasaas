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
| S05 source candidate | `17d729bbd32b075e3241a3ad0ab4f6278e6a4fa1`, based on integrated main `9bf0aa8346546e0621805a6de31280cf71af7e11`; includes the typed native foreign-tenant denial regression, the 480 × 520 native minimum window size, and dark tertiary text adjusted to pass the tested 4.5:1 contrast threshold. |
| S05 source candidate CI | Runs `50692298586` and `50694744288` passed all Windows, Linux and restricted PostgreSQL jobs on exact source revisions `86da211fcd96af2d06bb89a5ad08ba33674b3463` and `17d729bbd32b075e3241a3ad0ab4f6278e6a4fa1`. The latter Windows native no-bundle build took 12m32s. Prior exact-source run `50684708719` passed all jobs on `5c9f77cbdfe358199658e21b7ce86fc337242c92`. The final review handoff will be a documentation-only descendant; verify branch HEAD and its exact-revision CI before review. |
| Prior S05 validation handoff | `9e110ec9dd29bd321b992e957cf929c5addda0f8`; exact-revision run `50813764620` passed all jobs. The current formatting correction is a scoped descendant affecting only `apps/desktop/src-tauri/build.rs` and `apps/desktop/src-tauri/src/transport.rs`; verify its exact-revision CI before any phase decision. |

S04 is founder-accepted within scope with GOV-001 APPROVE, zero blocking/new findings and S04-F01 VERIFIED CLOSED. Reviewer provenance: separate AI session, prior S02/S03 review participation, no S04 implementation participation, exact model/session IDs unavailable. That historical reviewer was not the S04 implementer. S05 validation evidence is from the current implementation/validation session and is not independent phase review.

The latest separate GOV-001 review confirmed P01-AC01 through P01-AC04 PASS, the performance gate PASS and successful independent native transport validation against handoff `9e110ec9dd29bd321b992e957cf929c5addda0f8`. It identified QA-01 Rust formatting as the sole remaining mandatory blocker. The implementation session applied pinned Rust 1.93.1 formatting and locally passed `cargo +1.93.1 fmt -- --check`; the change is limited to whitespace and line wrapping in the two files listed above. Exact-revision CI is pending. Do not represent this formatting correction as independently verified until the reviewer confirms it, and do not record P01 acceptance before the founder decision.

## Governing requirements and existing records

Read `AGENTS.md`, `docs/quality/QUALITY_STRATEGY.md`, `docs/architecture/CORE_CONTRACTS.md`, `docs/decisions/DECISION_REGISTER.md`, ADR-001 through ADR-009 as relevant, `docs/roadmap/P01_FOUNDATION_SPEC_DRAFT.md`, `docs/roadmap/phases/PHASE_01_FOUNDATION.md`, `harness/FOUNDER_APPROVALS.md`, `harness/BUILD_STATUS.md`, and the S01-S04 validation reports. Treat the detailed P01 spec's S05 and P01-AC01 through P01-AC04 as the approved baseline. Review the evidence report `harness/P01_FOUNDATION_VALIDATION_REPORT.md` and this prompt, but verify every material claim against source, tests, runtime artifacts and CI.

## Evidence inventory

- Real PostgreSQL 17.12 integration: 69 tests passed locally with restricted application credentials and in the PostgreSQL CI job. The exact workflow uses an isolated, digest-pinned database. A fresh clone of the exact `5c9f77c` source installed from lockfiles and reran the 69-test suite.
- Frontend: 14 tests passed; Vite/TypeScript production build passed.
- Native Rust: 16 default tests passed; one opt-in real-backend integration test passed through the existing typed transport. A fresh checkout completed the Windows no-bundle release build and four native artifact exclusion checks.
- Advisories: npm audit found zero vulnerabilities; pip-audit found no known vulnerabilities and warned that pinned packages have no distribution hashes; cargo audit completed successfully. The audit-tool install emitted yanked-transitive-package warnings.
- Native development flow: actual Tauri operations read and created synthetic records in both organizations; entitlement requests were denied with safe correlation references. Direct database inspection matched persisted values to each organization ID.
- Recovery: a verified S04 HTTPS backend child was interrupted and automatically restarted on loopback. A measured listener recovery was 4.623 seconds; subsequent native reads retained the same session and correct tenant data.
- CI: post-integration main run `50654305774` passed on `9bf0aa8346546e0621805a6de31280cf71af7e11`. Exact S05 runs `50692298586` and `50694744288` passed on source revisions `86da211` and `17d729b`. Both covered Windows checks, Ubuntu desktop checks and restricted PostgreSQL security. Run `50694744288` is the current source revision and the Windows native no-bundle build took 12m32s. Prior run `50684708719` also passed on `5c9f77c` with Windows Server 2025 image `20261213.340.1`, Ubuntu 24.04.5 image `20261129.29.1`, and runner `2.338.2`.
- The user-facing native entitlement denial was observed. The test-only Rust integration `live_native_transport_denies_foreign_record_without_disclosure` now exercises a direct foreign record ID through the existing typed transport against the actual S04 HTTPS backend. A same-tenant read succeeds; the foreign read is denied with a valid correlation ID; the list excludes the foreign ID; and an admin-side persisted-record snapshot is unchanged. It is not a new IPC command and remains outside production builds.
- A clean checkout at source `86da211` completed fresh `npm ci` (zero vulnerabilities), a fresh Python 3.13.12 venv install from `requirements.lock`, documented S04 Prepare and synthetic provisioning, `npm test` (14 passed), `npm run build`, npm audit (0 advisories), backend integration (69 passed), Rust tests (16 passed, 1 ignored), and native `npm run dev:s04`. The later `17d729b` source change only adjusts the dark tertiary text token. The real Foundation window showed trusted backend connected and the conversation-first home. The native app restarted after the 480 × 520 config change and returned at the 900 × 700 default size. Actual native bottom-right edge dragging toward 300 × 400 stopped at 495 × 529 outer pixels, consistent with the 480 × 520 logical client minimum plus the window frame. Sidebar collapse/expansion worked; Settings opened by keyboard, dismissed with Escape, and returned focus to its trigger. Light/Dark/Light switching worked. Tab focus reached organization, Home, Settings, composer, attachment and model controls with visible focus. The original tertiary token measured 3.94:1 on `#292929`; corrected `#969696` measured 4.92:1, and the live Dark Settings view was rechecked. The test-only native transport test passed earlier on the unchanged typed transport with persisted state unchanged. The clean supervisor was stopped safely, leaving PostgreSQL and its volume running; the primary app was restored on HMR with backend connected, sidebar open and composer empty.
- Local host identity is Windows 11 Pro, 26H2, build 26300, UBR 10253, x64, with WebView2 Evergreen Runtime `159.0.4402.72`. Registry `ProductName=Windows 10 Pro` conflicts with CIM caption and EditionID, so the discrepancy is recorded rather than silently discarded.
- P01 performance update on 2026-12-21: the founder approved a 3-second backend process-to-ready ceiling and a 15-minute hosted Windows cold native build ceiling for the defined workloads. Repeated prebuilt-shell, authenticated-workspace, idle-resource, and backend interruption/recovery measurements are recorded in the validation report. They are implementation-session evidence, not independent verification. Recommendations for those measured workloads remain subject to founder disposition. Historical target misses are preserved.
- Minimum-size, the tested keyboard/focus path and a targeted dark-theme contrast correction were observed through actual native interaction. Installer validation, a full contrast audit and independent P01 review are not claimed as completed. The opt-in native transport validation command and prerequisites are documented in the current validation report for a separate reviewer.

## Residual obligations

Production authentication/credential lifecycle, durable audit retention, future agent execution authorization, distribution hash integrity, same-user/privileged-process/OS compromise limits, unavailable supplementary Daybreak evidence and safe temporary review-directory cleanup remain documented. The founder-approved backend and hosted build budgets are recorded; additional measured-workload recommendations await founder disposition. The reviewer must identify which items are P01 blockers under the approved specification and avoid turning deferred obligations into invented requirements.

The overall status is BLOCKED for phase readiness; individual criteria and tests are reported separately. P01 remains unaccepted. No P02 work is authorized.
