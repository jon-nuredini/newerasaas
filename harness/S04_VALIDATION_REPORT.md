# P01-S04 Change Validation Report - Functional Workspace and Reliability Foundation

## Current implementation addendum - 2026-12-20

### Decision

- **Local implementation checks:** PASS for the executed checks below.
- **S04 change-level Definition of Done:** BLOCKED pending separated GOV-001 R4 review and current-branch CI evidence. S04 and P01 are not accepted.
- **Branch and revisions:** `codex/p01-s04`; ADR-009 decision commit `7cf54833b3e1a6e6679494141940a46838e97df3`; implementation commit `b3148303aa10740903f69ba9fc266bb6175dd8e5`; V2 checkpoint `8207e87582ba30c6b9584fd3227e7c6ca9b095c0`; accepted `main` base `de28c17184bc042c1a98159170403b0d4251de18`. These commits are local and have not been pushed or merged.
- **Scope:** Approved P01-S04 workspace, trusted development transport, observability, redaction and recovery requirements. No S01-S03 security policy or schema migration was changed.
- **Transport:** ADR-009 selects ephemeral local TLS CA trust with a separately keyed, short-lived `127.0.0.1` server leaf, fixed HTTPS origin and typed Tauri operations. The native process validates TLS before bootstrap or bearer credentials are sent. React receives neither credential nor arbitrary destination/header authority. ADR-006 remains intact.
- **Trust and development boundary:** Synthetic actors, organizations and records only. The current user OS, native Tauri process, local supervisor, backend and isolated PostgreSQL environment are trusted. The design does not claim protection from an administrator, compromised OS/process or compromised trusted backend. Production authentication is not implemented.

### Current validation evidence

| Area | Result | Evidence and limits |
|---|---|---|
| PostgreSQL integration and regression | PASS | 68 tests passed in 62.08 seconds against actual PostgreSQL 17.12, with restricted application credentials and disposable test databases. The prior 64-test suite was preserved; four transport/certificate tests were added. Tests include wrong bootstrap-secret rejection. 1 Starlette/httpx deprecation warning remains. |
| Frontend tests | PASS | 10 tests passed across 2 files, including organization state isolation, stale responses, navigation, composer, theme, recovery, keyboard behavior and settings focus. |
| Native transport tests | PASS | 6 Rust tests passed: valid pinned CA-to-server-leaf TLS, impostor/plaintext credential non-transmission, malformed selectors, fixed endpoint construction and cached-session expiry. |
| Live native workspace | PASS | One `Foundation` native window was observed on Vite HMR with backend connected, server-verified Owner role and synthetic records. Authorized reads and creates were exercised in both organizations; administrator inspection confirmed persisted rows under the corresponding organization IDs. Entitlement denial returned a safe, correlated error. A wrong application-role password was rejected. |
| Tenant and denial behavior | PASS | Native organization switch showed only the selected tenant's records. Actual PostgreSQL tests retain cross-tenant denial, restricted-role checks and unchanged-state assertions. Denied entitlement was separately exercised. |
| Recovery | PASS | With the native app open, the exact S04 backend process was stopped and restarted. The shell remained responsive and recovered to connected status in 3,247 ms; the persisted record remained visible. No retry was added for non-idempotent record creation. |
| Frontend production build | PASS | `npm run build` succeeded with TypeScript and Vite 6.4.6. The last measured build took 1.31 seconds; the Tauri build's frontend step took 0.93 seconds. |
| Windows native build | PASS | `npm run tauri -- build --no-bundle -- --locked` succeeded after lock updates in 1 minute 4 seconds incremental time. Existing `STATIC_VCRUNTIME` deprecation warning remains. |
| npm advisory scan | PASS | `npm audit --audit-level=moderate` found 0 vulnerabilities after Vite update to pinned 6.4.6. See the advisory investigation table below. |
| Rust advisory scan | PASS | A RustSec audit first found 19 vulnerabilities plus one unsoundness warning in older locked packages. Compatible lock updates and a direct test-only Rustls pin resolved these findings. Final `cargo audit` scanned 440 locked dependencies and exited 0 with no findings. |
| Python advisory scan | PASS | `pip-audit` found no known vulnerabilities in `requirements.lock` with `--no-deps`. The tool warns that package hashes are absent, so distribution provenance is not verified. |
| Production artifact exclusion | PASS | Scanned the Vite JS/CSS/HTML output and release EXE (4 artifacts total) for development transport variables, test-auth route markers and protected operation strings; none were found. The production backend archive exclusion test also passed in the PostgreSQL suite. |
| Whitespace and scope | PASS | `git diff --check` passed. The source, infrastructure, tests and documentation changes are limited to S04 plus the scoped Rust security lock updates. No push or merge has occurred. |
| Windows/Linux CI | NOT_RUN | No CI run exists for this unpushed revision. Remote CI and Linux desktop execution remain unverified. |

### Dependency advisory investigation

#### Vite 6.3.5 baseline

The original lockfile was audited before the Vite update and returned 13 advisory entries. Vite is a development/build dependency, not part of the deployed frontend artifact; its dev server and build chain still create local-development and CI exposure. The server is configured for loopback. This narrows network exposure but does not eliminate malicious local/browser interactions. Vite 6.4.6 is a compatible pinned update, passed the frontend tests/build and is clean in the current npm audit.

| Advisory | Severity and concrete condition | Applicability and resolution |
|---|---|---|
| [GHSA-g4jq-h2w9-997c](https://github.com/advisories/GHSA-g4jq-h2w9-997c) | Low. A same-name file and symlink in Vite's public directory can bypass filesystem restrictions when the dev server is exposed. | Dev-only; requires a reachable dev server and attacker-controlled filesystem entry. Fixed in Vite 6.3.6. |
| [GHSA-jqfw-vq24-v9c3](https://github.com/advisories/GHSA-jqfw-vq24-v9c3) | Low. HTML path traversal can bypass `server.fs` for SPA/MPA handling. | Dev-only; requires access to the dev endpoint. Fixed in Vite 6.3.6. |
| [GHSA-93m4-6634-74q7](https://github.com/advisories/GHSA-93m4-6634-74q7) | Moderate. Backslash path normalization on Windows bypasses `server.fs.deny`. | Windows dev-server exposure; fixed in Vite 6.4.1. |
| [GHSA-4w7w-66w2-5vf9](https://github.com/advisories/GHSA-4w7w-66w2-5vf9) | Moderate. Traversal through optimized dependency source-map requests can read files outside the project. | Dev-only, requires a reachable server and usable source-map path; fixed in Vite 6.4.2. |
| [GHSA-p9ff-h696-f583](https://github.com/advisories/GHSA-p9ff-h696-f583) | High. Vite's HMR `vite:invoke` / `fetchModule` path can disclose arbitrary files if a malicious origin reaches an inadequately protected websocket. | Dev-only, network/HMR exposure and origin conditions required; fixed in Vite 6.4.2. |
| [GHSA-v6wh-96g9-6wx3](https://github.com/advisories/GHSA-v6wh-96g9-6wx3) | Moderate. A Windows UNC path passed to `launch-editor` can trigger outbound NTLM authentication. | Requires Windows NTLM and an attacker-triggered editor path; fixed in Vite 6.4.3 / `launch-editor` 2.14.1. |
| [GHSA-698v-4r3x-3vcv](https://github.com/advisories/GHSA-698v-4r3x-3vcv) | Moderate. Percent characters in a Windows editor path are not escaped before command-shell use. | Requires attacker-influenced path reaching editor middleware; fixed in Vite 6.4.4 / `launch-editor` 2.14.2. |
| [GHSA-r825-w8mm-5pxw](https://github.com/advisories/GHSA-r825-w8mm-5pxw) | Moderate. Attacker-controlled paths can be interpreted as editor command-line options under affected editor configurations. | Requires editor middleware, a vulnerable editor/configuration and attacker-influenced path; fixed in Vite 6.4.4 / `launch-editor` 2.14.2. |
| [GHSA-587h-7wmj-h5pm](https://github.com/advisories/GHSA-587h-7wmj-h5pm) | High. Windows path checks can be bypassed with crafted path suffixes, allowing a malicious path to reach shell handling. | Requires Windows editor middleware and attacker-controlled path; fixed in Vite 6.4.4 / `launch-editor` 2.14.2. |
| [GHSA-9jrq-w75r-8gcw](https://github.com/advisories/GHSA-9jrq-w75r-8gcw) | Low. Cross-origin script execution in custom middleware mode when inline module scripts expose sensitive client values. | Not applicable to this default SPA configuration; fixed in Vite 6.4.4. |
| [GHSA-rq7h-c2jc-7f22](https://github.com/advisories/GHSA-rq7h-c2jc-7f22) | Moderate. A path collision can expose host files on non-Windows systems. | Not applicable to this Windows host; Linux CI does not currently run the dev server. Fixed in Vite 6.4.4. |
| [GHSA-fx2h-pf6j-xcff](https://github.com/advisories/GHSA-fx2h-pf6j-xcff) | Moderate. Windows NTFS alternate data streams and 8.3 aliases can bypass `server.fs.deny`. | Requires exposed Windows dev server and sensitive files in allowed directories; fixed in Vite 6.4.3. |
| [GHSA-p4f5-76q4-ffq7](https://github.com/advisories/GHSA-p4f5-76q4-ffq7) | Critical, CVE-2026-140097. Crafted module resolution can inject executable source into an exposed Vite dev server. | Dev-server compromise/RCE conditions; fixed in Vite 6.4.6. The patch passed current frontend checks. |

All 13 baseline advisories are covered by the selected 6.4.6 release. They do not affect the bundled frontend directly, but several could compromise development files or execution if their preconditions were met. Current audit evidence is point-in-time; rerun before later readiness review.

#### RustSec baseline

The first `cargo audit` reported 19 vulnerability records and one unsoundness warning across the lockfile. The affected lock entries were updated without adding an HTTP/3 feature to the active Windows desktop graph: `quinn-proto` 0.11.13 to 0.11.19; `quinn-udp` 0.5.14 to 0.5.16; `rustls` 0.23.37 to 0.23.46; `rustls-webpki` 0.103.9 to 0.103.17; `webpki-root-certs` 1.0.6 to 1.0.10; and `rand` 0.9.2 to 0.10.5 during the compatible Quinn update. The direct Rustls pin is used for certificate tests. Six native tests, the Windows build and the final 440-dependency RustSec scan passed after locking.

### Functional, audit and redaction evidence

- The native transport uses a fixed HTTPS origin, pinned ephemeral CA, TLS verification, redirects disabled, no proxy, HTTP/1 only and typed operation commands. Tests reject plaintext and an unpinned endpoint before credential-bearing HTTP is sent. The backend rejects missing and wrong bootstrap secrets. A prior live attempt using a CA certificate as the server leaf failed with Rustls `CaUsedAsEndEntity`; it was corrected to a CA plus a separately signed non-CA IP SAN server leaf and retested.
- The development supervisor passes trust material only through process environment/stdin, removes those environment values from the native process immediately after reading them, keeps private signing/CA material out of frontend variables, and deletes temporary leaf key files after the backend loads its TLS context. The supervisor's isolated dev composition is not included in production backend source artifacts.
- Workspace selection is only a request. The backend resolves actor and membership and enforces role, entitlement, tenant filters and RLS. The React workspace clears/isolates state on org changes and ignores stale responses. No sensitive record, credential or authority is stored in localStorage.
- Correlation IDs are generated by backend middleware, overwrite untrusted inbound `X-Request-ID`, and link response/error references with structured audit and bounded diagnostics. The audit event schema is versioned and allowlisted; request bodies and raw exception details are not logged. Redaction tests use a synthetic seeded secret and verify both secret removal and useful non-sensitive metadata.
- Audit events are emitted to structured application logs only. Durable audit retention and a tenant audit query surface remain outside this S04 scope and are not claimed as implemented.

### Performance, support and remaining obligations

- **Observed on this host only:** Windows 11 Pro 26H2 build 26300.10253, Node 24.13.1, npm 11.8.0, Python 3.13.12, Rust/Cargo 1.93.1, PostgreSQL 17.12. One native window appeared within approximately 10 seconds in the observed live launch; this was not instrumented. A live tenant read took 657 ms from organization selection to the authorized workspace becoming visible. Frontend build was 1.31 seconds; an earlier actual backend process-to-healthy measurement was 1,362 ms; backend interruption recovery was 3,247 ms; the prior cold native build was 3m17s and the post-lock incremental release build was 1m04s. These are separate single-host samples, not guarantees.
- Founder-proposed development targets remain provisional: native startup <=15 seconds, backend process-to-healthy <=2 seconds, frontend build <=6 seconds, cold native build <=4 minutes, backend status recovery <=17 seconds. Current samples are within those targets, but sample count is too small to recommend final P01 budgets.
- Existing workflow configuration references floating `windows-latest` and Ubuntu 24.04; current runner image versions and durations are unavailable because this branch was not published. Linux build/test evidence is not available.
- **Remaining blocking evidence:** separated GOV-001 R4 technical review of this revision, current Windows and Linux CI, and founder S04 acceptance. The implementer did not independently approve the implementation. This report does not claim P01 acceptance or production security readiness.
- **Residual obligations:** bearer replay within session lifetime; in-flight authorization changes; compromised application-role/host trust boundaries; dependency distribution hash verification; production authentication/session/transport; durable audit retention; authenticated desktop transport for any future production backend; future AI-agent execution authorization; and dependency/Windows runner drift remain tracked. No new S04 architecture blocker was established in the executed tests.
- **Current next action:** prepare this local implementation and evidence for a separated GOV-001 reviewer. Do not push or merge without the next founder authorization. At final inspection the native application and Vite HMR were running, with Northstar Studio selected and the backend connected. The founder requested PC shutdown after this work, so this ephemeral development state will end when shutdown begins. No P02 or S04/P01 acceptance is authorized.

## Historical validation snapshot - 2026-12-19

The following sections preserve the original blocked assessment and its evidence before the founder authorized ADR-009 and authenticated workspace integration. Its historical blockers are resolved in the current addendum; its historical test counts and claims are not current results.

### 1. Decision

- **Verdict:** BLOCKED
- **Validation level:** Change
- **Date/time and environment:** 2026-12-19; Windows 11 Pro 26H2, build 26300.10253; 32 GB RAM; 414.6 GB free on C:.
- **Revision / branch / dirty state:** `8207e87582ba30c6b9584fd3227e7c6ca9b095c0` / `codex/p01-s04` / dirty implementation and validation documentation.
- **Scope / phase / requirements references:** Founder-authorized remaining P01-S04 scope; P01-AC01 through P01-AC04; S02 credential transport gate; ADR-006.
- **Risk:** R4. The intended slice joins tenant authorization, credential transport, audit/redaction and desktop behavior. An incorrect boundary could expose cross-tenant business data.
- **Summary:** V2 is checkpointed locally. The Vite advisory set was resolved with a scoped Vite update. Backend correlation, structured audit, safe errors and tested redaction are implemented. Seven frontend tests and 64 PostgreSQL 17.12 integration/regression tests pass, and the Windows native build succeeds. The protected desktop two-organization workflow remains blocked because the approved S02 security design prohibits sending bearer credentials over loopback until trusted endpoint identity and authenticated transport are established under ADR-006. No safe development-only desktop identity transport is approved in the repository. S04 and P01 are not accepted.

## 2. Acceptance criteria

| Criterion ID / reference | Expected outcome | Test or evidence | Status |
|---|---|---|---|
| P01-AC01 - Windows local baseline | Pinned frontend builds and the native Windows shell launches | `npm run build`, Tauri `--no-bundle` build and visible native dev window passed on the current host | PASS |
| P01-AC01 - clean checkout and current CI | Reproducible setup and CI execute the current revision | No clean worktree or current-branch GitHub Actions run. Changes are unpushed and no push was authorized | NOT_RUN |
| P01-AC02 - PostgreSQL security foundation | Two synthetic tenants, restricted credentials, cross-tenant denial, role and entitlement checks, no denied side effects | Full PostgreSQL suite passed, including the preserved S02/S03 cases; restricted application role and real PostgreSQL 17.12 are used by the existing fixture runner | PASS |
| P01-AC02 - desktop workspace demonstration | Desktop-selected organization is only a request; backend verifies identity, membership, role and entitlement for actual reads and creates | Not connected from desktop. The display-only chooser remains non-authoritative and does not call protected routes. Credential transport is blocked by the approved S02 gate | BLOCKED |
| P01-AC03 - migrations and data constraints | Empty/prior migration and tenant constraints remain valid | Preserved migration and security tests passed in the 64-test PostgreSQL run; no schema or migration changes were made in this S04 increment | PASS |
| P01-AC04 - request and audit correlation | Server-owned correlation links requests, decisions, operations, audit and safe errors | Five PostgreSQL S04 tests verify authorized and denied operations, correlation, structured audit fields, persisted state and safe failures | PASS |
| P01-AC04 - redaction and desktop failure handling | Synthetic secrets stay out of tested logs/errors; the shell survives backend failure and recovers | Five PostgreSQL S04 tests cover synthetic secrets and safe errors; native outage/restart was observed, and seven frontend tests cover unavailable, repeated failures, malformed health response and timeout | PASS |
| S04 workspace state isolation | Organization-scoped data cannot leak through stale frontend responses | No protected frontend request exists before safe transport is approved; no organization data is persisted locally | BLOCKED |

## 3. Executed checks

| Check ID | Exact command or review procedure | Exit code / result counts | Status | Evidence / reason |
|---|---|---:|---|---|
| S04-FE-01 | `npm test` | 0; 7 passed | PASS | Sidebar/chooser boundary, composer, theme/settings/focus, outage/retry, malformed response, timeout and unmount cancellation |
| S04-FE-02 | `npm run build` | 0; TypeScript and Vite build succeeded | PASS | Vite production bundle completed; observed Vite build times were 0.74-1.06 seconds |
| S04-NATIVE-01 | `npm run tauri -- build --no-bundle -- --locked` | 0; cold native build completed in 3m17s | PASS | Windows Tauri debug target compiled. Existing `STATIC_VCRUNTIME` deprecation warning remains |
| S04-PG-01 | `& "$env:TEMP\newerasaas-p01-s04-validation\Scripts\python.exe" tools\run_local_validation.py` | 0; 64 passed in 43.73s, 1 Starlette deprecation warning | PASS | Actual PostgreSQL 17.12, isolated temporary test databases and restricted application credentials; preserves the 59 S02/S03 tests and adds five S04 backend tests |
| S04-DEP-01 | `npm audit` | 0; zero vulnerabilities | PASS | Current locked npm tree, including Vite 6.4.6 and pinned frontend test tools |
| S04-DEP-02 | Installed `pip-audit==2.10.1` in a temporary environment, then ran `python -m pip_audit -r requirements.lock --no-deps --disable-pip` | 0; no known vulnerabilities | PASS | Tool warned that locked distributions do not have hashes; this does not verify artifact provenance |
| S04-SEC-01 | Review of prior Vite 6.3.5 findings and Vite 6.4.6 changelog; loopback dev-server configuration inspected | 13 prior npm advisory entries; patched tree audit clean | PASS | Vite 6.4.6 is the narrow compatible version update. The dev server remains bound to `127.0.0.1`; local browser and malicious local process risks still warrant normal care. The old critical Vite advisory applied to network-exposed dev servers and is fixed in 6.4.6 ([GHSA-p4f5-76q4-ffq7](https://github.com/advisories/GHSA-p4f5-76q4-ffq7), [Vite 6.4.6 changelog](https://github.com/vitejs/vite/blob/v6.4.6/packages/vite/CHANGELOG.md)) |
| S04-DESK-01 | Launch `npm run tauri -- dev`; inspect native window and interact with theme, sidebar, composer and native maximize | 1 intended native window visible after recovery; HMR active | PASS | App showed connected status. Sidebar collapse/reopen, dark/light/system theme controls, multiline composer and native maximize were exercised. No live AI request was made |
| S04-REC-01 | Stop and restart local backend while native app is open | unavailable state observed, then connected state restored | PASS | Shell remained usable during outage. The frontend health hook uses a 1.5-second request timeout and 1/2/4/8/15-second failure backoff. Exact UI recovery elapsed time was not instrumented |
| S04-PERF-01 | Start locked backend environment on a disposable loopback port and poll `/health` | 1,362 ms from process start to healthy response | PASS | One representative measurement only; not a performance guarantee |
| S04-GIT-01 | `git diff --check`; inspect status and change inventory | 0; whitespace check clean | PASS | V2 checkpoint only is committed. Implementation and this report are uncommitted. No push or merge performed |
| S04-CI-01 | Existing GitHub Actions workflow reviewed | No run for current unpushed changes | NOT_RUN | The workflow uses floating `windows-latest`, Node 24.13.1, Python 3.13.12 and Ubuntu 24.04 for PostgreSQL checks. Current runner image version and CI duration are unavailable |

## 4. Capability-specific evidence

- **Frontend and native toolchain:** Node 24.13.1, npm 11.8.0, Rust/Cargo 1.93.1 and Vite 6.4.6. Windows reports Windows 11 Pro, 26H2, build 26300.10253. This host and toolchain were tested; this does not establish a broader Windows support matrix.
- **Backend and database:** Python 3.13.12 in a temporary environment created from the existing `requirements.lock`; actual PostgreSQL server 17.12. The repository `.venv` remains untouched. The database fixture runner uses a disposable database and leaves the persistent development database intact.
- **Vite advisory investigation:** Vite 6.3.5 had 13 advisory entries across the dependency audit, including high/critical issues and Windows-specific path/editor conditions. Vite is a development dependency and is not part of the bundled frontend, but dev-server and build-time compromise remain relevant. Vite 6.4.6 was selected because it is a compatible scoped fix and the current npm audit reports zero vulnerabilities. This does not assert that every local development threat is eliminated.
- **Correlation and audit:** The backend creates a UUID correlation ID per HTTP request and overwrites arbitrary inbound `X-Request-ID`; the same ID is returned in response header/body where applicable and included in structured audit/diagnostic events. Events use allowlisted fields and do not log request bodies. Logs currently go to the configured Python logger/output; durable audit retention and a tenant audit query surface were not introduced by this scope.
- **Redaction and errors:** Tests use synthetic seeded secrets for bearer credentials, database connection strings and exception details. They verify safe responses and tested audit/diagnostic output while retaining non-sensitive error codes, component, exception type and correlation ID. This is tested-path evidence, not universal redaction coverage.
- **Recovery:** The actual desktop shell remained visible during a backend stop and returned to connected state after restart. Frontend unit tests additionally cover two consecutive failures before recovery, malformed health response, abort on timeout and abort on unmount. Protected non-idempotent operations are not automatically retried.
- **Startup and build timing:** Vite dev server reported ready in 304 ms; the native window appeared within approximately 10 seconds of the dev command in the observed run. `npm run build` tool wall times were approximately 3.6-4.4 seconds. The cold native build took 3m17s. Backend process-to-healthy response measured 1,362 ms on a temporary loopback port. Only a single local sample exists for each measure.
- **CI:** No current-branch GitHub Actions execution was possible without publishing the branch. `windows-latest` is floating, so the current workflow does not identify a fixed Windows runner build. Linux and CI timing for this revision remain unverified.

## 5. Findings

| ID | Severity | Location | Expected vs actual / reproduction | Evidence | Owner / next action |
|---|---|---|---|---|---|
| S04-B01 | Blocking | `harness/S02_SECURITY_DESIGN.md` - Credential transport gate; `docs/decisions/ADR-006-desktop-backend-draft.md` | Protected desktop reads/creates require a bearer session, but the approved S02 gate prohibits sending it to loopback until authenticated transport and trusted endpoint identity are established. No approved development-only transport is present | Repository contract inspection; protected routes remain test-harness-only and the desktop chooser makes no protected requests | Founder: decide whether to authorize a concrete development-only transport that satisfies the existing gate or leave this demonstration blocked |
| S04-B02 | Blocking | `apps/desktop/src/app/App.tsx`; `services/backend/s02/api.py` | The user-requested functional two-organization desktop workspace cannot be demonstrated end-to-end while S04-B01 is unresolved. A frontend selection cannot authorize a tenant | No new organization-scoped frontend requests; database role/entitlement functionality remains exercised by actual PostgreSQL integration tests | Implementation resumes after S04-B01 decision; retain server-authoritative identity and membership checks |
| S04-E01 | Evidence gap | `.github/workflows/foundation.yml` | Windows and Linux CI were not run against the current unpushed changes; no fixed Windows runner version is recorded | Local Windows native build passed; workflow currently uses `windows-latest` | Run the existing workflow after a separately authorized publication; record its actual runner and durations |
| S04-E02 | Evidence gap | Current S04 change | Exact desktop recovery time, devtools console output, clean-checkout reproducibility and broad redaction coverage are not independently measured | Native recovery was observed; tests cover bounded cases only | Measure remaining required evidence during final S04 validation; do not claim these as passed |

## 6. Decisions, limitations and residual risk

- **Baseline issues:** Existing S02 security design and ADR-006 transport requirements remain the controlling boundary. No accepted backend identity, membership, role or entitlement logic was changed.
- **Mandatory evidence still missing:** Approved safe desktop credential transport; end-to-end authorized workspace reads/creates and denial checks through the native desktop; stale-response/state isolation around real organization requests; current Windows/Linux CI; independent GOV-001 review of this R4 implementation; founder S04 acceptance.
- **Compatibility:** Current host is one tested Windows 11 Pro build. `windows-latest` runner identity is not pinned, and Linux desktop behavior was not tested.
- **Candidate performance budgets for founder approval:** On this host, consider initial native window ready within 15 seconds, backend healthy within 2 seconds, `npm run build` within 6 seconds, cold no-bundle native build within 4 minutes, and backend status recovery within 17 seconds after the backend becomes healthy. These are candidate thresholds derived from one local sample and the configured retry schedule, not approved guarantees. Record actual CI duration before proposing a CI budget.
- **Residual risks:** Backend audit output is structured but not durably retained by this change. Dependency distribution hashes remain unverified. Vite and toolchain advisories can change; rerun audits before readiness. The existing bearer replay, in-flight authorization and future production-auth/agent obligations remain as recorded in S02/S03 evidence.
- **Impact on established behavior:** S01-S03 source and database schema/policies were not changed. The 59 existing PostgreSQL security tests remain in the suite and passed. The production artifact allowlist includes only the new observability module needed by production health/error handling; test-auth components remain excluded.
- **Recovery or rollback readiness:** V2 has a local checkpoint at `8207e87582ba30c6b9584fd3227e7c6ca9b095c0`. Remaining work is uncommitted and can be reviewed/reverted by file or commit without touching accepted `main`; no persistent database data was deleted.

## 7. Approval and next action

- **Implementer:** Codex implementation session; not an independent reviewer.
- **Validator:** Change checks were executed by the implementation session; independent validation is pending.
- **Independent reviewer (required for R3/R4):** Pending. The separate reviewer must inspect actual source, transport boundary, runtime evidence and test behavior under GOV-001 and disclose provenance.
- **Human approval reference:** Founder authorized S04 implementation and accepted V2 only as a working baseline; final S04 and P01 acceptance are pending.
- **Definition of Done:** Not satisfied.
- **Next action:** Obtain the founder's decision on a safe development-only authenticated desktop transport. Then complete the protected two-organization workflow, run current Windows/Linux CI and remaining S04 acceptance checks, prepare a separated AI review, and request founder acceptance. Do not start P02.

**This change-level report does not establish S04 acceptance, P01 phase acceptance, production security certification, or authorization to push/merge.**
