# P01-S04 Independent Security Review Package

> Historical handoff status note: the targeted review described below was completed with GOV-001 verdict APPROVE. The founder subsequently accepted S04; S04-F01 is VERIFIED CLOSED. The exact accepted review handoff is `e47e5af6650ed0e277a8d10b1940869247b861e0`, with CI run `50650391612` passing all jobs. Keep the detailed review evidence below as historical evidence, not as a current pending-review instruction. P01 phase acceptance remains NOT_RUN.

## Consolidated targeted S04 review handoff

This handoff adds two focused review targets to the prior GOV-001 evidence: (A) S04-F01 certificate initialization remediation and (B) restoration of the V2 conversation-first home with development validation controls moved into a development-only Settings workspace. The earlier GOV-001 **APPROVE** verdict remains historical evidence for its exact prior candidate. It is not a verdict on this revision. Do not reopen the general architecture review unless concrete evidence demonstrates a material regression.

| Reference | Revision or status |
|---|---|
| Accepted `main` baseline | `de28c17184bc042c1a98159170403b0d4251de18` |
| Previous published baseline | `980bcadf086bae2e5f9ec681236e6f30ff537819` |
| Certificate correction | `ceee611325d5e8209a9530812bee6efdf0f32923` |
| Final visual/source correction | `21004bbdf7746fbb198eed3129de09fccc4765a4` |
| Final review handoff | The published branch head containing this package and prompt; verify its exact hash and ancestry before review |
| Verified CI before this handoff evidence update | [run `50647838957`](https://github.com/jon-nuredini/newerasaas/actions/runs/50647838957) passed Windows, Ubuntu 24.04 desktop and restricted PostgreSQL jobs on `bfda2a4361c458770ea1b821cf8fcc94f07fba96`; verify the final branch head's own workflow before review |
| Finding status | S04-F01 and this visual correction are implemented and locally tested, pending targeted independent verification. Neither is marked `VERIFIED CLOSED` |
| Acceptance status | S04 and P01 remain unaccepted; production security certification is not claimed |

### A. S04-F01 certificate initialization

Inspect the original malformed non-PEM initialization failure and the correction in `apps/desktop/src-tauri/src/transport.rs`, its focused Rust tests and the relevant pinned dependency entries. Verify valid ADR-009 trust-root initialization, rejection of empty/malformed/invalid certificate material, safe initialization errors, and trusted endpoint communication. Confirm untrusted endpoints are rejected before bootstrap or bearer credentials are transmitted, and verify no unrelated source or security controls changed. Preserve the exact prior finding severity and the distinction between source tests, CI and independent evidence.

### B. Conversation home and dev-only validation workspace

Inspect `apps/desktop/src/app/App.tsx`, `SettingsDialog.tsx`, `DevelopmentWorkspaceDialog.tsx`, `WorkspacePanel.tsx`, `App.test.tsx`, `styles/app.css`, and `scripts/verify-production-artifacts.mjs` at the exact published revision. Confirm the home contains the integrated title bar, collapsible sidebar, organization switcher, centered greeting and composer, without workspace headings, records, IDs, role labels, entitlement controls or create controls. Confirm the V2 centered layout is restored and remains the primary home composition.

Verify the validation workspace is reachable through Settings only in the authorized development composition, that production artifacts exclude its entry point and controls, and that closing it returns to the unchanged home. Challenge organization switching and stale response isolation. Require positive authorized reads and creates and the separate entitlement denial through the relocated interface, alongside negative tenant isolation cases. Confirm the frontend only requests organization context and remains non-authoritative for identity, role, entitlement and tenant access. Inspect real request/response and persisted state where available; do not infer security from presentation or response codes alone.

### Existing evidence and limitations

- Local evidence on source commit `21004bbdf7746fbb198eed3129de09fccc4765a4`: 69 restricted-role PostgreSQL 17.12 tests, 14 frontend tests, 16 Rust tests, frontend production build, Windows no-bundle native build, four-artifact exclusion scan, and npm advisory scan with zero findings. The PostgreSQL run emitted one existing Starlette/httpx deprecation warning; the native build emitted the existing `STATIC_VCRUNTIME` deprecation warning. CI run `50647838957` then passed all three jobs on handoff revision `bfda2a4361c458770ea1b821cf8fcc94f07fba96`; the Windows cold native build took 11m25s against the unchanged provisional 4-minute target.
- The production scan is marker-based and checks listed development strings; it is not a general binary proof. No dependencies or backend source changed in the visual correction.
- Vite returned HTTP 200 at `127.0.0.1:1420`. One native process/window was present, but the computer-control surface reported it minimized and did not expose its UI tree. This implementation session therefore has no new manual visual confirmation of the final screen, theme rendering or native sidebar interaction.
- Prior reviewer provenance remains: a separate AI session under GOV-001, prior S02/S03 review participation, no participation in S04 implementation or remediation, and unavailable exact model/session identifiers. The earlier review did not include independent supervisor restart or native desktop runtime validation. Keep all evidence sources separate.
- Preserve performance misses, production obligations, dependency distribution integrity, outstanding disposable review-directory cleanup, unavailable supplementary scan evidence and other residual risks recorded in `S04_VALIDATION_REPORT.md`.

The separate reviewer must inspect the exact published source and handoff commits, check ancestry and CI, and return an explicit GOV-001 verdict with findings, severity, source locations, reproduction evidence, impact, correction and blocking status. Do not mark S04-F01 `VERIFIED CLOSED`, accept S04/P01, or claim production security readiness.

## Historical targeted S04-F01 follow-up handoff

The prior separated GOV-001 review returned **APPROVE** for the implementation source `81cbc114f267d57dd37c66aab4b592ab1dc149f2` and handoff `c329cd80aef085e4cb7cb43e20e8dbbf62eabe65`, with zero blocking findings and one low-severity, non-blocking finding, S04-F01. The founder authorized only the narrow pin-initialization correction. Do not repeat the general architecture review unless concrete evidence shows a regression.

| Reference | Revision or status |
|---|---|
| Accepted main baseline | `de28c17184bc042c1a98159170403b0d4251de18` |
| Prior reviewed source and handoff | `81cbc114f267d57dd37c66aab4b592ab1dc149f2` / `c329cd80aef085e4cb7cb43e20e8dbbf62eabe65` |
| Corrected source candidate | `ceee611325d5e8209a9530812bee6efdf0f32923` |
| Final handoff revision | Verify and record the current remote `codex/p01-s04` head that contains this package and the focused prompt |
| Current-revision CI | Run `50638451900` completed successfully against `ceee611325d5e8209a9530812bee6efdf0f32923`; all Windows, Ubuntu 24.04 desktop and Ubuntu 24.04 PostgreSQL jobs passed |
| S04-F01 state | Implemented and locally tested; pending targeted independent verification. Not `VERIFIED CLOSED` |
| Founder status | The founder acknowledged the prior technical verdict and authorized the narrow correction. S04 and P01 acceptance remain pending. |

### Prior independent evidence and limits

- The reviewer found that malformed non-PEM input passed native transport initialization; later TLS verification still rejected the endpoint before credentials were sent.
- The prior independent evidence was 69 PostgreSQL, 10 frontend and 6 Rust tests, plus verified production artifact exclusion.
- The reviewer was a separate AI session under GOV-001, had participated in earlier S02/S03 reviews, and did not participate in S04 implementation or remediation. Exact model build and session identifiers were unavailable.
- Independent supervisor restart and native desktop runtime validation were not performed. Implementation-session runtime evidence is recorded separately in `S04_VALIDATION_REPORT.md`.

### Narrow verification requested

Inspect `apps/desktop/src-tauri/src/transport.rs`, its new regression tests, the exact three-file source commit, lockfile changes, and CI evidence. Verify rejection of empty, malformed, non-certificate, non-CA, invalid-profile, expired and extra-certificate inputs; successful initialization and trusted endpoint communication; rejection of untrusted endpoint communication before application credentials; safe initialization errors; and absence of unrelated source changes. Preserve the original endpoint identity, TLS and credential lifecycle controls. The prior baseline's original behavior should be distinguished from the corrected result.

The corrected local suites report 16 Rust, 10 frontend and 69 restricted PostgreSQL tests passed. CI run `50638451900` passed all three jobs, including locked Rust tests, artifact exclusion, the Windows native build, Python tests and the PostgreSQL-security job. Its Linux runner image was Ubuntu 24.04, runner version `2.338.2`; the Windows job used the `windows-latest` label, but its resolved OS image revision was not available from readable logs. Local native runtime evidence shows that the development supervisor certificate initialized successfully. The final handoff commit is the revision containing this package and the focused reviewer prompt; record its exact revision in the publication report. The reviewer must disclose provenance, issue an explicit technical verdict, and leave S04-F01 pending founder closure.

### Preserved visual and operational notes

- Historical observation, superseded by the consolidated correction above: the earlier candidate showed synthetic workspace controls under the composer and exposed appearance only in Settings. The visual correction is now implemented in source commit `21004bbdf7746fbb198eed3129de09fccc4765a4`; independent verification remains pending.
- Carry the existing performance misses into S05 unchanged: native startup 21.989 seconds versus provisional 15 seconds; cold Windows CI native builds 9m15s and 11m20s versus provisional 4 minutes.
- The disposable review directory cleanup remains outstanding. Its `source\apps\desktop\node_modules` junction points to the workspace dependency tree. Remove only the exact junction first, without recursion, and remove the temporary root only after verifying no reparse points remain and after separate authorization.

## Review status

This is an implementation-agent handoff under GOV-001. It is not a security approval, phase acceptance, or production certification. The reviewer must be a separate AI session that did not participate in the S04 implementation or remediation.

| Reference | Revision or status |
|---|---|
| Accepted main baseline | `de28c17184bc042c1a98159170403b0d4251de18` |
| Candidate source branch | `codex/p01-s04` |
| Candidate source revision | `81cbc114f267d57dd37c66aab4b592ab1dc149f2` |
| Final review handoff revision | The published branch head containing this package and prompt; verify and record the exact head before review |
| Current branch CI | Run `50624904696` passed on the source revision above; all Windows and Linux jobs completed successfully |
| Founder status | Publication and CI authorized. S04 acceptance and P01 phase acceptance are not granted. |

Read [the standalone reviewer prompt](S04_REVIEWER_PROMPT.md) and [the validation report](S04_VALIDATION_REPORT.md). Inspect the exact published candidate and actual source, tests, CI and runtime evidence. The package is a navigation aid, not a substitute for inspection.

## Approved S04 scope and acceptance criteria

The controlling P01 scope is `docs/roadmap/P01_FOUNDATION_SPEC_DRAFT.md`, especially sections 2, 3, 5, 6 and 7 and P01-AC01 through P01-AC04. The founder authorized the remaining S04 scope and the focused transport decision in ADR-009. S04 must preserve the V2 conversation-first visual direction and S01-S03 security guarantees.

- **P01-AC01:** Reproducible pinned Windows foundation, actual native shell and synthetic fixtures, with current CI evidence. Record actual versions, commands, results and runner image versions.
- **P01-AC02:** Two isolated synthetic tenants; owner, employee and denied roles; allow, deny and unknown entitlement cases; direct API and identifier tampering; membership removal; tenant mismatch; actual restricted database credentials; no leakage or unauthorized state changes.
- **P01-AC03:** Empty and prior synthetic migration behavior, tenant constraints, application-role enforcement, failure and recovery evidence. S04 made no schema or RLS policy migration.
- **P01-AC04:** Server-owned request/audit correlation, denied actions, seeded-secret redaction, safe desktop errors, backend interruption and recovery.
- **S04 desktop requirements:** Authenticated development transport, actual organization-scoped reads and creates, foreign-tenant denial, separate entitlement denial, stale-response isolation, native keyboard/window behavior, bounded recovery, no live AI, no production authentication, no real customer data.

The performance values in the founder directive are provisional development targets, not production guarantees. The latest instrumented window-ready sample is 21.989 seconds against the provisional 15-second target; the reviewer should treat this as a measured miss. The implementation report proposes repeated clean measurements and founder consideration of a revised development target before P01 readiness.

## Scoped commits

The branch retains history and is based on accepted `main`. The scoped S04 commit sequence is:

1. Visual Foundation V2: `8207e87582ba30c6b9584fd3227e7c6ca9b095c0`.
2. ADR-009 transport decision: `7cf54833b3e1a6e6679494141940a46838e97df3`.
3. S04 transport, workspace, observability and validation implementation: `b3148303aa10740903f69ba9fc266bb6175dd8e5`.
4. Initial S04 validation handoff: `13bca36718a5f0224acc94628016a02c6544ad02`.
5. CI coverage, production artifact exclusion check and favicon correction: `063794be3db0749d99c3d8528ab75ba729681413`.
6. Clean-checkout portability fixes and supervisor import regression test: `81cbc114f267d57dd37c66aab4b592ab1dc149f2`.
7. Candidate publication evidence and review handoff: the final branch head containing this package and reviewer prompt.

Only `codex/p01-s04` was pushed. `main` remains at the accepted baseline above; no merge or history rewrite was performed.

## Complete changed-file inventory

The candidate branch's complete scoped file inventory, including this package and the reviewer prompt, is:

```text
.github/workflows/foundation.yml
apps/desktop/index.html
apps/desktop/package-lock.json
apps/desktop/package.json
apps/desktop/public/favicon.svg
apps/desktop/scripts/dev-s04.mjs
apps/desktop/scripts/verify-production-artifacts.mjs
apps/desktop/scripts/vite-dev.mjs
apps/desktop/src-tauri/Cargo.lock
apps/desktop/src-tauri/Cargo.toml
apps/desktop/src-tauri/capabilities/main.json
apps/desktop/src-tauri/gen/schemas/capabilities.json
apps/desktop/src-tauri/icons/icon.png
apps/desktop/src-tauri/src/health.rs
apps/desktop/src-tauri/src/main.rs
apps/desktop/src-tauri/src/transport.rs
apps/desktop/src-tauri/tauri.conf.json
apps/desktop/src/app/App.test.tsx
apps/desktop/src/app/App.tsx
apps/desktop/src/app/components/Composer.tsx
apps/desktop/src/app/components/Notice.tsx
apps/desktop/src/app/components/SettingsDialog.tsx
apps/desktop/src/app/components/Sidebar.tsx
apps/desktop/src/app/components/TitleBar.tsx
apps/desktop/src/app/components/WorkspacePanel.test.tsx
apps/desktop/src/app/components/WorkspacePanel.tsx
apps/desktop/src/app/icons.tsx
apps/desktop/src/app/useBackendStatus.ts
apps/desktop/src/app/useTheme.ts
apps/desktop/src/app/workspaceApi.ts
apps/desktop/src/main.tsx
apps/desktop/src/styles/app.css
apps/desktop/src/styles/tokens.css
apps/desktop/src/vite-env.d.ts
apps/desktop/vite.config.ts
apps/desktop/vitest.config.ts
docs/decisions/ADR-009-trusted-desktop-development-transport.md
docs/decisions/DECISION_REGISTER.md
harness/BUILD_STATUS.md
harness/FOUNDER_APPROVALS.md
harness/S04_INDEPENDENT_REVIEW_PACKAGE.md
harness/S04_REVIEWER_PROMPT.md
harness/S04_VALIDATION_REPORT.md
infra/s04/README.md
infra/s04/compose.yaml
infra/s04/s04.ps1
services/backend/main.py
services/backend/requirements.lock
services/backend/requirements.txt
services/backend/s02/api.py
services/backend/s02_test_auth/app.py
services/backend/s04/__init__.py
services/backend/s04/demo_data.py
services/backend/s04/dev_app.py
services/backend/s04/observability.py
services/backend/tests/test_s02_artifact.py
services/backend/tests/test_s04_dev_transport.py
services/backend/tests/test_s04_observability.py
services/backend/tests/test_s04_transport_certificates.py
services/backend/tools/build_production.py
services/backend/tools/provision_s04_demo.py
services/backend/tools/s04_dev_server.py
services/backend/tools/s04_dev_supervisor.py
```

## Architecture and security evidence to inspect

### ADR-009 transport and trust establishment

The accepted design is a narrow native-mediated development transport:

```text
React -> typed Tauri commands -> Rust reqwest client -> fixed loopback HTTPS API -> existing server authorization -> restricted PostgreSQL application role
```

Inspect ADR-009, `services/backend/tools/s04_dev_supervisor.py`, `services/backend/tools/s04_dev_server.py`, `services/backend/s04/dev_app.py`, and `apps/desktop/src-tauri/src/transport.rs`.

- The local supervisor generates an ephemeral P-256 CA key/certificate and a separately keyed non-CA IP-SAN server leaf. Both certificate lifetimes are eight hours. Only the public CA certificate reaches the native process; the CA private key remains in supervisor memory. The backend receives the leaf certificate/key through a bounded JSON message on inherited stdin.
- The supervisor provisions a random 48-byte URL-safe bootstrap value and a random signing key for the isolated development composition. Database credentials come from ACL-restricted files under `%LOCALAPPDATA%\NewEraSaaS\S04`, not source or command arguments.
- The backend writes leaf material to a temporary directory under its S04 secret directory, loads it into the Uvicorn SSL context, and then deletes the temporary files. It binds to `127.0.0.1:8766` with access logging disabled.
- The native process receives the public CA certificate and bootstrap value through non-`VITE_` environment variables. Rust removes those variables on initialization. It trusts only the provided certificate, requires HTTPS and the fixed `https://127.0.0.1:8766` origin, disables proxy and redirects, limits HTTP to 1.1, and applies timeouts. Bootstrap and bearer credentials are sent only inside requests after TLS identity verification.
- The development session route uses constant-time bootstrap comparison and a fixed synthetic actor; the bearer session lifetime is 600 seconds. Rust validates the returned lifetime and keeps the token in process memory. Organization, actor membership, role, entitlement and record authorization are re-evaluated by the backend and existing S02/S03 logic.
- The supervisor retries backend restart at most three times with bounded delay and the same in-memory per-run keys. A whole supervisor restart creates a new trust relationship and credentials. Temporary certificate files are removed after TLS context loading; child processes are stopped and transient configuration references cleared during orderly shutdown. Memory erasure against same-user/administrator inspection is not claimed.
- Initial trust is established by the trusted local supervisor, which launches both processes and supplies the CA pin directly. The transport does not protect against compromise of that supervisor, the current user/OS, the native process, a privileged administrator or the trusted backend. Same-user process inspection and in-memory bearer replay during the 600-second session are residual risks.

The reviewer must independently determine whether this is actual endpoint authentication and credential confidentiality, rather than encrypted communication alone, and must inspect the implementation and tests for evidence of verification before any credential-bearing request.

### Native IPC and production exclusion

- `apps/desktop/src-tauri/src/main.rs` registers these operation-specific commands only in debug builds: `backend_status`, `workspace_context`, `list_records`, `read_record`, `create_record` and `check_optional_entitlement`. The release handler contains only `backend_health_status`. There is no generic HTTP proxy or frontend-controlled destination, arbitrary path or authorization header.
- `apps/desktop/src-tauri/capabilities/main.json` permits only the main window's necessary close, minimize, maximize-state, drag and maximize-toggle operations. Production CSP remains restrictive; dev CSP only adds loopback Vite/HMR endpoints.
- The production backend archive includes only `s04/observability.py`, not `s04/dev_app.py`, supervisor/server, test identity composition or development session routes. Python tests inspect the source archive. `apps/desktop/scripts/verify-production-artifacts.mjs` checks built HTML/JS/CSS and optionally the Windows release executable for listed development markers.
- Verify compile/package configuration and built artifacts directly. Marker scans are bounded evidence and do not prove absence of every possible development capability.

### Workspace, audit and redaction

- The organization picker is a requested workspace context. React receives verified context and authorized records from the backend; it cannot assert identity, membership, role, entitlement or tenant authority.
- Typed native commands accept only scoped values. The backend resolves identity and membership, checks role and synthetic entitlement, scopes operations and preserves RLS. Tests cover positive reads and creates in both tenants, direct cross-tenant access, denied entitlement and persisted state.
- React clears organization-scoped data during selection changes and rejects stale responses. Automated frontend tests cover deferred responses; a native forced-delay smoke check is described in the validation report and should not be overstated as a full deterministic end-to-end test.
- Server-owned correlation replaces inbound request IDs. Versioned allowlisted audit events carry operation, verified actor/organization when appropriate, outcome, reason, event ID, timestamp and correlation. Diagnostics omit request body and raw exception details. Seeded synthetic secrets exercise redaction while positive assertions retain useful safe diagnostic metadata.
- Audit output currently goes to structured application logs. Durable retention and a tenant audit interface are deferred and not claimed.

## Validation evidence

The implementation report records the exact commands and results. The local latest results are 69 PostgreSQL 17.12 tests, 10 frontend tests, six Rust tests, zero npm audit findings, no known Python audit findings, a prior clean 440-dependency RustSec scan, a successful Windows release build and four-artifact production exclusion scan. PostgreSQL tests use disposable resources and restricted credentials. The one Starlette/httpx deprecation warning remains.

Native smoke evidence includes authorized reads/creates in each synthetic tenant with persisted rows, foreign-tenant denial through native IPC/TLS/backend, separate entitlement denial, a backend restart recovery sample, keyboard and window resizing, WebView2 console inspection and a forced-delay organization-switch test. The exact methods and limits are in `S04_VALIDATION_REPORT.md`.

### CI

The first current-branch run, [50622910360](https://github.com/jon-nuredini/newerasaas/actions/runs/50622910360) on `063794be3db0749d99c3d8528ab75ba729681413`, passed Windows checks but failed Linux Rust tests because the tracked Tauri PNG was absent and failed Linux PostgreSQL test collection because the supervisor indexed `LOCALAPPDATA` at import time. The corrected candidate adds the PNG and a regression test for import without that Windows environment variable. The rerun, [50624904696](https://github.com/jon-nuredini/newerasaas/actions/runs/50624904696) on `81cbc114f267d57dd37c66aab4b592ab1dc149f2`, passed all three jobs. Windows completed frontend tests/build, npm audit, 6 Rust tests, a no-bundle native Windows build, production artifact exclusion, and 4 backend tests with 65 PostgreSQL-only cases skipped because the Windows job has no database. Linux desktop completed frontend tests/build, npm audit, 6 Rust tests, RustSec audit of 440 dependencies and artifact exclusion. The restricted PostgreSQL 17.12 job passed all 69 tests and the Python advisory check. The run used Windows Server 2025 image `windows-2025-vs2026` release `20261213.340` and Ubuntu 24.04 image release `20261129.29`, both on runner `2.338.2`. Windows cold Tauri build took 9m15s, above the provisional 4-minute target. The full Windows job took 16m49s, Linux desktop 11m01s and PostgreSQL 1m08s. The CI warning reports `actions/checkout@v4` and `actions/setup-python@v5` were forced from Node.js 20 to Node.js 24 after the Node 20 deprecation. Linux CI validates Rust and packaging inputs, not a running Linux Tauri GUI application.

The Windows job covers frontend tests/build, npm audit, Rust tests, Tauri Windows no-bundle build, frontend/native exclusion scan, and backend tests. PostgreSQL CI uses the pinned PostgreSQL 17.12 container and restricted-role test suite plus Python dependency audit. Ubuntu desktop CI covers frontend tests/build, npm audit, Rust tests, RustSec audit and frontend artifact scan; it does not claim a native Linux Tauri launch. `windows-latest` is a moving runner label and the actual image version must be read from the run logs.

## Required review disposition

For each concrete finding, record severity, exact source location, attack or failure mechanism, reproduction evidence, impact, required correction and blocking status. Separate implementation defects from evidence gaps, documented design limits and future production obligations. Challenge positive as well as negative behavior; rejection-only tests do not establish authorized operation correctness.

The reviewer must provide model/session provenance and previous participation. Exact model/session identifiers are not supplied by this package. The reviewer must not claim human certification or guaranteed security. Record the exact revision inspected, test commands and result counts, limitations, findings and explicit GOV-001 verdict. Founder acceptance remains separate.
