# P01 Foundation Validation Report

## 1. Decision

- **Verdict:** BLOCKED
- **Validation level:** Phase
- **Date:** 2026-12-20
- **Source baseline:** `9bf0aa8346546e0621805a6de31280cf71af7e11` on `main`, including accepted S04
- **S05 evidence candidate:** `b09ec89fbdb4f739fd23bc849eebcf2dd19c3bb3`
- **Validation branch:** `codex/p01-s05`
- **Risk:** R4. The phase combines authentication, tenant isolation, database privileges, native credential transport and recovery.
- **Summary:** S01-S04 are accepted within slice scope. The integrated PostgreSQL, frontend and Rust regressions pass, exact-revision Windows/Linux/PostgreSQL CI passes, and the native development flow completed authorized operations in both synthetic organizations. Phase readiness remains blocked by unapproved performance budgets, missing direct native foreign-tenant denial evidence, incomplete clean-checkout/native interaction evidence, and the required separate GOV-001 P01 review and founder phase decision. P01 acceptance remains NOT_RUN.

## 2. Acceptance traceability matrix

| Criterion | Approved requirement | Implementation and decisions | Existing and new evidence | Status | Limitation and acceptance eligibility |
|---|---|---|---|---|---|
| P01-AC01 - Reproducibility | Clean checkout reproduces the pinned Windows development environment, actual desktop shell and synthetic fixtures; real CI runs baseline checks. | S01 pinned toolchain and desktop shell; S04 development supervisor and ADR-009 trusted HTTPS transport; `.github/workflows/foundation.yml`. | Clean CI checkouts passed run `50654305774` on Windows Server 2025, Ubuntu 24.04.5 and isolated PostgreSQL 17.12. Local pinned versions were Node 24.13.1, npm 11.8.0, Python 3.13.12, Rust/Cargo 1.93.1. The existing native Tauri window was inspected and used; S04 PostgreSQL fixtures loaded. | BLOCKED | CI does not launch the actual native UI. This turn did not recreate a clean local checkout or repeat a cold native launch. Manual window-edge resizing and a complete manual keyboard path were not verified. Host OS naming is inconsistent between the registry (`Windows 10 Pro`, 26H2, build 26300.10253) and the prior S04 report (`Windows 11 Pro`, same build). A native artifact was built without bundling; installer validation is N/A for this non-release foundation gate. Requires additional controlled evidence and resolved host identification before final phase eligibility. |
| P01-AC02 - Isolation | Two tenants and owner/employee/denied roles use restricted application credentials. Direct ID tampering, membership removal, tenant mismatch and unauthorized actions are denied without leakage or writes. Role and entitlement are independent. | S02 actor-aware forced RLS and restricted application role; S03 server-authoritative role and entitlement checks; ADR-009 typed native operations. | Local S02-S04 integration suite: 69 passed against PostgreSQL 17.12. `test_s03_foreign_ids_and_client_tenant_tampering_are_denied`, role/default-deny and independent entitlement tests, and S04 foreign/entitlement state-preservation tests passed. Through the actual native app, Northstar and Cedarline each returned authorized records and each accepted a create; the separate forecasting entitlement was denied in both. Direct SQL inspection confirmed the two new rows were stored under organization IDs `...4201` and `...4202` respectively. | PASS for AC02 | The native UI has no foreign-record identifier input, so a direct foreign-record denial was not initiated through native IPC in this run. The actual restricted-role backend tests cover foreign IDs and unchanged state. The specific additional native denial demonstration in the S05 directive remains BLOCKED evidence, not a known implementation defect. |
| P01-AC03 - Data baseline | Empty initialization and safe upgrade, constraints, transaction failure and recovery are validated. | Versioned Alembic `0001_security`, database privilege and revision-specific RLS policy contracts, serialized migration and savepoint-protected backfill. | The 69-test real PostgreSQL suite passed, including `test_s02_06_migration_failure_lock_retry_and_backfill`, policy drift tests, privilege drift tests and backfill atomicity tests. S02 and S04 servers reported PostgreSQL 17.12. Exact-revision CI run `50654305774` passed its isolated restricted-role database job. | PASS for tested migration scope | The S04 persistent synthetic database was not reset or deleted. Clean empty-database and migration recovery evidence is from disposable integration fixtures. |
| P01-AC04 - Observability | Correlated requests and audit outcomes, seeded-secret redaction, safe desktop errors and restart/network behavior. | S04 observability and error handling; ADR-009 fixed-origin native transport. | The 69-test suite includes correlated allow/deny audit checks, untrusted request-ID replacement, synthetic secret redaction, safe unexpected error checks, and no-state-change denial assertions. In the native app, entitlement denials showed short correlation references and safe text. A controlled backend process interruption recovered in 4.623 seconds; the native session subsequently read both persisted organization-specific records. | PASS for tested boundaries | Structured events are emitted to process logs; durable audit retention is explicitly outside S04/P01 scope. Runtime process log contents were not captured in this turn. Redaction is only claimed for tested paths, not universally. |

## 3. Executed checks

| Check | Command or procedure | Result | Status | Evidence / limitation |
|---|---|---:|---|---|
| S02-S04 PostgreSQL integration | From `services/backend`: `.\.venv\Scripts\python.exe tools\run_local_validation.py` | 69 passed, 1 existing Starlette/httpx deprecation warning, 63.52 seconds | PASS | Actual PostgreSQL 17.12, restricted application credentials; tests use disposable databases/roles and clean up. |
| Frontend regression | From `apps/desktop`: `npm test` | 14 passed, 2 files, 12.31 seconds test duration | PASS | Covers workspace isolation, stale results, theme persistence, focus restoration, error recovery, keyboard composer behavior and production composition. |
| Frontend production build | `npm run build` | TypeScript passed; Vite 6.4.6 build completed in 1.30 seconds | PASS | Single local run. Full command wall time was about 5.9 seconds. |
| Native Rust regression | From `apps/desktop/src-tauri`: `cargo test --locked` | 16 passed, 0 failed | PASS | Includes certificate pin validation and unauthenticated impersonator rejection. |
| Windows native release build | `npm run tauri -- build --no-bundle -- --locked` | Passed; warm local release build reported 33.61 seconds | PASS | `STATIC_VCRUNTIME` deprecation warning. This is not a cold CI build or installer test. |
| Production artifact exclusion | `node scripts/verify-production-artifacts.mjs --native` | 4 artifacts passed | PASS | Marker-based allowlist/exclusion check; not a general binary proof. |
| Frontend dependency advisories | `npm audit --audit-level=moderate` | 0 vulnerabilities | PASS | Also passed on Windows and Linux CI. |
| Python dependency advisories | CI `pip-audit==2.10.1 -r services/backend/requirements.lock --no-deps --disable-pip` | No known vulnerabilities found | PASS | Auditor warned that hashes are absent and recommends fully hashed pinned distributions. Hash integrity remains an open risk. |
| Rust dependency advisories | CI `cargo audit`, after installing `cargo-audit 0.23.0 --locked` | Job passed, scanning 440 locked crate dependencies | PASS | The audit-tool install warned that two of its locked transitive packages are yanked; this is an audit-tool build warning, not an advisory finding in the application lock. Preserve it for toolchain maintenance. |
| Exact post-integration CI | GitHub Actions run `50654305774`, head `9bf0aa8346546e0621805a6de31280cf71af7e11` | Windows `checks`, Ubuntu `desktop-linux`, and Ubuntu `postgres-security` all succeeded | PASS | Windows CI: 14 frontend, 16 Rust, native no-bundle build, 4 artifact checks, 4 Python tests and 65 PostgreSQL-only skips. Linux: 14 frontend, 16 Rust, artifact check and cargo audit. PostgreSQL: 69 passed and pip audit passed. |
| Exact S05 candidate CI | GitHub Actions run `50659408880`, head `332867be20b8c347bdd8af07e27fa126219d4f06` | Windows `checks`, Ubuntu `desktop-linux`, and restricted PostgreSQL `postgres-security` all succeeded | PASS | Windows Server 2025 image `20261213.340.1`, Ubuntu 24.04.5 image `20261129.29.1`, runner `2.338.2`. Windows: 14 frontend, 16 Rust, native no-bundle build (9m37s), 4 artifact checks, Python tests, 65 PostgreSQL-only skips. Linux: 14 frontend, 16 Rust, build, artifact and cargo audit. PostgreSQL: 69 passed and pip audit passed. |
| Final S05 handoff CI | GitHub Actions run `50661736967`, head `b09ec89fbdb4f739fd23bc849eebcf2dd19c3bb3` | Windows `checks`, Ubuntu `desktop-linux`, and restricted PostgreSQL `postgres-security` all succeeded | PASS | Windows Server 2025 image `20261213.340.1`, Ubuntu 24.04.5 image `20261129.29.1`, runner `2.338.2`. Windows: 14 frontend, 16 Rust, native no-bundle build (13m03s), 4 artifact checks, Python tests, 65 PostgreSQL-only skips. Linux: 14 frontend, 16 Rust, build, artifact and cargo audit. PostgreSQL: 69 passed and pip audit passed. Linux prerequisite installation took 14m52s; this is hosted-runner setup time, not application runtime. |
| Native two-tenant reads and creates | Actual Tauri window, Settings > Development > Workspace validation | Northstar and Cedarline each showed only its synthetic records and accepted a server-confirmed create | PASS | Rows were then inspected through the S04 admin connection and matched tenant IDs `...4201` and `...4202`. No credentials were printed. |
| Native entitlement denial | Actual Tauri window, `Check access` in each organization | Both requests were denied with safe message and distinct correlation references | PASS | Persisted records were unchanged for these denied checks. |
| Native direct foreign-record denial | Attempted via the supported development workspace interface | Interface exposes no client record-ID operation | BLOCKED | Do not inject arbitrary IPC or add debug operations. Backend and RLS tests provide the required real-PostgreSQL denial evidence; a safe native denial demonstration needs an approved disposable membership/fixture method or test capability. |
| Native backend interruption/recovery | Terminated only the verified loopback S04 HTTPS backend child and observed supervisor restart | Listener returned on `127.0.0.1:8766` under a new server process in 4.623 seconds; native app later read persisted Northstar/Cedarline rows | PASS | One measured cycle, plus one earlier unmeasured recovery cycle. No database container or PostgreSQL 17.9 process was stopped. |
| Native GUI screenshot, keyboard and resizing | CUA inspected one native window and observed conversation home, Settings and workspace. A subsequent user-input event redirected the screenshot surface to the active ChatGPT window. | Home was directly visible earlier; final Settings state remained in the accessibility tree. No reliable final screenshot/edge-resize observation after the input event. | BLOCKED | Automated frontend keyboard/focus tests passed. Manual native edge resizing and final theme rendering are unverified; do not claim completion. |
| PostgreSQL service preservation | `pg_ctl --version`, Windows service status, Docker container inspection | Windows `postgresql-x64-17` remained Running and reports PostgreSQL 17.9. Both Docker servers report PostgreSQL 17.12. | PASS | Existing service and data were not changed. S02 and S04 Docker ports remain loopback-only at 5433 and 5434. |

## 4. Runtime and persisted-state evidence

- The exact integrated source baseline was `9bf0aa8346546e0621805a6de31280cf71af7e11`; the worktree was clean on `codex/p01-s05` before this report was authored.
- One Tauri `foundation-desktop.exe` window was running at window ID `919942`; HMR listened at `127.0.0.1:1420`. The integrated shell displayed the conversation-first home, current organization switcher, backend connected status and empty composer. The development validation controls were reachable in Settings and outside the home.
- Native creates were `P01 integrated native validation 2026-12-20` in organization `00000000-0000-0000-0000-000000004201` and `P01 Cedarline native validation 2026-12-20` in organization `00000000-0000-0000-0000-000000004202`. Both persisted after backend recovery. These are synthetic development records and remain in the persistent S04 demo database to preserve it.
- The actual native UI authenticated against the restarted pinned backend and reloaded the same organization context and records. A separate direct native cross-tenant identifier denial was not available through the UI contract.
- Safe entitlement denials in both tenants returned only the user-facing message and correlation reference. The corresponding backend tests assert audit correlation, redaction and state preservation. Durable audit logs are not implemented or claimed.
- PostgreSQL S02 and S04 containers used `postgres:17.12-trixie@sha256:1b1eb5b6a5814539681da4115da7c68dba070af277f94e0a771b05d3b2ff4b3a`; S02 bound to `127.0.0.1:5433` and S04 to `127.0.0.1:5434`. The Windows PostgreSQL 17.9 service stayed running.

## 5. Verified support matrix

| Component | Verified configuration | Status and limits |
|---|---|---|
| Local Windows host | Registry reports `ProductName=Windows 10 Pro`, `EditionID=Professional`, `DisplayVersion=26H2`, build `26300.10253`; 32 GiB RAM; about 404.9 GiB free on C: | Actual native app and Windows build ran here. The registry product label conflicts with the prior S04 report calling the same build Windows 11 Pro; record the build and resolve the label before making a formal supported-OS claim. No other local Windows versions tested. |
| Windows CI | Microsoft Windows Server 2025; `windows-latest`; image `20261213.340.1`; runner `2.338.2` | Run `50654305774` passed. `windows-latest` is a moving alias. This is CI build/test evidence, not a customer desktop support claim. |
| Linux CI | Ubuntu 24.04.5 LTS, image `20261129.29.1`; runner `2.338.2` | Run passed frontend, Rust, artifact and Rust advisory checks. Linux desktop GUI runtime was not launched. |
| Node/npm/Vite | Node 24.13.1, npm 11.8.0, Vite 6.4.6 | Node is pinned in CI and package lock; local values observed. |
| Rust/Cargo | 1.93.1, `x86_64-pc-windows-msvc`, minimal profile | `apps/desktop/rust-toolchain.toml` pins 1.93.1; native Windows build passed. |
| Python | 3.13.12 | CI pin and local interpreter match. |
| PostgreSQL | PostgreSQL 17.12 in both digest-pinned containers; separate Windows PostgreSQL 17.9 service remains running | Real integration tests passed against 17.12 using restricted application roles. No PostgreSQL 17.9 database was modified. |
| WebView2 | Required by Tauri on Windows; the native app launched successfully on this host | The exact Evergreen Runtime version was not reliably resolved from the queried registry/path. Do not claim a version or broader support. |
| Native build prerequisites | Windows MSVC toolchain/SDK available through successful local and CI no-bundle builds; Linux prerequisites are installed by the workflow | Installer and signed-update paths were not built or validated. |

## 6. Performance investigation and candidate budgets

Preserve all measurements and the original provisional targets:

| Workload | Recorded evidence | Original provisional target | Current interpretation |
|---|---:|---:|---|
| Development/native startup | 21.989 seconds instrumented in prior S04 work; a separate later S04 observation said the window appeared in about 10 seconds without instrumentation | 15 seconds | Miss is recorded. The start/end definitions differ or are undocumented, so these values are not interchangeable. This turn did not cold-start the native app. |
| Backend process-to-healthy | Prior measured sample 1.362 seconds | 2 seconds | One historical sample below target; not remeasured this turn. |
| Time to authorized workspace visible | Prior live sample 657 ms from organization selection | Not separately set | One sample only; no repeated distribution. |
| Frontend production build | Prior sample 1.31 seconds; this run Vite 1.30 seconds and full command about 5.9 seconds | 6 seconds | One local run below target, but prior command timing methodology is not fully specified. |
| Backend recovery | Prior sample 3.247 seconds; this run 4.623 seconds | 17 seconds | Both observed samples below target; only the current cycle used an explicit stopwatch, and neither establishes p95. |
| Local incremental native build | Prior 14.09 seconds; this run warm release target build 33.61 seconds | Cold build target 4 minutes | Different build modes and cache state; not comparable to cold clean CI. |
| Windows CI no-bundle release build | Historical values 9m15s, 11m20s, 10m06s, 10m32s and 9m58s; exact integration run 11m13s (11m25s step wall time); final S05 handoff run 13m03s | 4 minutes cold native build | Clear miss. Clean hosted Windows runners compile the locked release dependency graph. `npm ci`, frontend build and Tauri orchestration are included in the workflow step wall time. |
| Full integration workflow | Run `50654305774`: 17:05:06-17:25:00 UTC, 19m54s | No approved total-CI budget | First observed complete integrated run for this revision. |

Suggested budgets for founder approval before P01 readiness validation. These are proposals, not accepted gates:

- Development launch: define separate timestamps for supervisor invocation, backend healthy, native window visible and first authenticated workspace ready. Propose p95 <=25 seconds from supervisor start to visible shell on the named Windows host, with at least 10 cold launches. Keep the existing 15-second target recorded until the founder changes it.
- Authenticated workspace readiness: propose p95 <=3 seconds from selecting an organization to verified authorized records on the named local host, at least 10 runs.
- Backend process-to-healthy: retain <=2 seconds as provisional, measured from child process creation to a successful health response, at least 10 runs.
- Frontend build: retain <=6 seconds for full `npm run build` on the named local host, p95 over at least 10 clean and warm runs reported separately.
- Recovery: retain <=17 seconds from backend child exit to a successful native authenticated read after recovery, p95 over at least five controlled runs.
- Cold Windows CI release build: propose <=12 minutes for the exact no-bundle Tauri release command on the documented Windows Server 2025 runner image, measured over at least five clean runs. Keep local incremental build separate. No Linux native cold-build budget is proposed without a Linux Tauri build measurement.
- Full CI: set a separate end-to-end budget only after repeated run durations are collected.

The samples do not establish an optimization root cause beyond clean-runner Rust compilation dominating the Windows build. No optimization or target change was made. Founder approval of measurement definitions and budgets is required before a final performance pass.

## 7. Operational obligations

| Obligation | P01 status | Classification |
|---|---|---|
| Production authentication and production credential lifecycle | Not implemented | Explicitly out of P01 S05 scope; future phase obligation. Development-only test authentication remains isolated. |
| Durable audit retention and tenant audit UI | Not implemented | Explicitly out of S04 scope; P01 evidence requires correlated emitted events, not durable retention. Preserve as future operational obligation. |
| Future AI-agent execution authorization | Not implemented | Future-phase obligation; no agent execution is in P01 scope. |
| Dependency distribution hashes | Not present in Python lock; `pip-audit` warns about missing hashes | Residual supply-chain risk. The approved P01 criteria require pinned dependencies and advisory checks; the CI audit passes. Do not claim artifact hash integrity. Founder/quality-policy owner should decide whether to add a hash gate before pilot/release. |
| Same-user, privileged-process and OS compromise | Not defended against | Explicit ADR-009 trust boundary, not a P01 defect. |
| Supplementary Daybreak scan | Unavailable in prior review | Supplementary evidence only; not a required P01 gate in the approved phase spec. Do not claim it passed. |
| Disposable review-directory cleanup | Outstanding; historical directory contains a dependency junction | Do not traverse/delete through the junction. Use the previously documented separately authorized safe procedure; not a P01 acceptance criterion. |
| Provisional performance targets and misses | Open | Must resolve measurement definitions and budgets before a P01 readiness verdict. |
| Independent integrated P01 review and founder phase acceptance | Pending | Mandatory R4/GOV-001 and founder acceptance gates. |

## 8. Findings and blocking evidence

| ID | Severity | Location / criterion | Expected vs actual | Owner / next action |
|---|---|---|---|---|
| P01-E01 | Evidence gap | P01-AC01, QA desktop shell | CI builds a clean checkout but does not launch its native UI; local native launch was observed, but this turn did not perform a clean-checkout cold start, manual edge resize, or a full native keyboard pass. | Validation owner: obtain controlled evidence without stopping the founder's live app; confirm exact host OS label and WebView2 runtime version. |
| P01-E02 | Evidence gap | P01-AC02, native end-to-end step 10 | Backend/RLS tests reject foreign IDs with restricted credentials, but the supported native UI accepts only typed organization context and record content, so the reviewer could not invoke an invalid foreign record ID through the real native command contract. | Validation owner: demonstrate a denied membership/tenant context using a disposable isolated fixture and native flow, or document why the existing approved native contract makes this denial unrepresentable while preserving exact backend evidence. Do not add unrestricted IPC. |
| P01-E03 | Performance gate | P01-AC01 / approved detailed spec section 6 | 21.989-second startup and 11m13-second cold Windows release build exceed the original 15-second and 4-minute provisional targets. | Founder: approve measurement definitions and revised budgets or retain original gates and authorize a narrow evidence-backed investigation. |
| P01-E04 | Governance gate | GOV-001, R4 | Implementation-session evidence is not independent phase review. No separate P01 review has been performed. | Separate AI reviewer: inspect exact S05 candidate, evidence, tests and residual risks with disclosed provenance. Founder then decides phase acceptance. |

## 9. Approval and next action

- **Implementer/validator:** this S05 execution session. It did not independently approve its own implementation.
- **Independent reviewer:** pending separate GOV-001 integrated P01 review; package and prompt are prepared in `P01_INDEPENDENT_REVIEW_PACKAGE.md` and `P01_REVIEWER_PROMPT.md`.
- **Founder decisions:** approve/adjust the proposed performance definitions and budgets; decide whether the native foreign-tenant denial evidence gap is resolved by the existing integration tests or needs an isolated demonstration; then decide P01 phase acceptance after independent review.
- **Definition of Done:** not satisfied.
- **Next action:** publish the S05 validation record to `codex/p01-s05`, verify current-revision CI, then request the separate P01 review. Keep P01 phase acceptance NOT_RUN and do not begin P02.
