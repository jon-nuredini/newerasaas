# P01-S04 Consolidated Targeted Security Verification Directive

> Historical prompt notice: this directive was satisfied by the final targeted GOV-001 review, which returned APPROVE with zero blocking and zero new findings. The founder accepted S04 and marked S04-F01 VERIFIED CLOSED. The prompt is retained as historical traceability and must not be used to imply that review or acceptance is still pending.

You are the separate AI reviewer under GOV-001. This is a focused verification of (A) S04-F01 certificate initialization remediation and (B) the final home-screen correction and development-only validation workspace separation. The prior independent review returned APPROVE for an earlier exact S04 candidate, with zero blocking findings and one low-severity non-blocking S04-F01. Preserve that historical verdict and its limits. It does not approve this revision. Do not repeat a general architecture review unless concrete evidence shows a material regression.

## Exact review target

- Repository: `jon-nuredini/newerasaas`
- Branch: `codex/p01-s04`
- Accepted `main`: `de28c17184bc042c1a98159170403b0d4251de18`
- Prior reviewed source: `81cbc114f267d57dd37c66aab4b592ab1dc149f2`
- Prior review handoff: `c329cd80aef085e4cb7cb43e20e8dbbf62eabe65`
- Previous published baseline: `980bcadf086bae2e5f9ec681236e6f30ff537819`
- Certificate correction source: `ceee611325d5e8209a9530812bee6efdf0f32923`
- Final visual/source correction: `21004bbdf7746fbb198eed3129de09fccc4765a4`
- Final review handoff: verify the exact published branch HEAD containing this prompt and review package; inspect the actual commit and ancestry rather than relying on this text.
- Verified CI on the pre-evidence-update handoff: [run `50647838957`](https://github.com/jon-nuredini/newerasaas/actions/runs/50647838957) completed successfully against `bfda2a4361c458770ea1b821cf8fcc94f07fba96` across Windows, Ubuntu 24.04 desktop and restricted PostgreSQL jobs. A handoff-only evidence update follows; identify and verify the workflow run for the exact final published branch head. Do not infer a pass from the local report.

Verify repository state, branch and remote. Inspect the complete diff from the previous published baseline through the final source candidate. The visual correction inventory is `apps/desktop/src/app/App.tsx`, `apps/desktop/src/app/App.test.tsx`, `apps/desktop/src/app/components/SettingsDialog.tsx`, `apps/desktop/src/app/components/DevelopmentWorkspaceDialog.tsx`, `apps/desktop/src/styles/app.css` and `apps/desktop/scripts/verify-production-artifacts.mjs`. Confirm that no backend, Rust transport, migration, Tauri capability, CSP or dependency changes are included in this correction.

## A. S04-F01 to verify

The original failure mechanism was malformed non-PEM input accepted during `Transport::from_environment()` initialization. The earlier reviewer established that later TLS verification rejected communication before bootstrap or bearer credentials were sent.

Inspect the correction and tests for:

- Empty, malformed non-PEM, invalid DER, non-CA, wrong path length, wrong key usage, non-P-256, expired and multiple-certificate input rejection during initialization.
- Successful initialization with the ADR-009 short-lived P-256 self-signed CA profile.
- Successful HTTPS with a trusted CA-issued server leaf.
- Untrusted endpoint rejection before any bootstrap or bearer credential is transmitted.
- Safe failure codes and diagnostics that never expose certificate input or sensitive configuration.
- Preservation of fixed endpoint identity verification, TLS checks, redirects/proxy behavior, credential lifecycle, production exclusion, and all unrelated accepted security controls.
- Absence of unrelated source changes or weakened assertions.

Reproduce any material discrepancy against the prior reviewed source where practical. Inspect executable assertions and actual test/CI evidence rather than relying on the implementation report. For the certificate-only correction, the reported local results were 16 Rust, 10 frontend and 69 restricted PostgreSQL tests; CI run `50638451900` passed its Windows/Linux/PostgreSQL jobs. After the visual correction, the implementation-session local results were 16 Rust, 14 frontend and 69 PostgreSQL tests. The prior independent counts were 6 Rust, 10 frontend and 69 PostgreSQL. Keep these evidence sources distinct.

## B. Final visual correction and workspace separation to verify

Inspect the actual production and development builds, source, tests and route composition. Verify that:

- The home retains the integrated title bar, collapsible sidebar, functional organization switcher, centered greeting and compact composer.
- Organization workspace heading, recent work, synthetic record listings/IDs, role badge, entitlement controls, create form, separators and explanatory labels are absent from the home.
- The V2 central positioning is restored and does not rely on the removed functional layout override.
- The development validation workspace is reached through Settings in the development composition and closing it returns to the conversation-first home.
- The production build excludes the validation controls and route, backed by the actual artifact output and its scan limitations. A runtime preference or CSS hiding alone is insufficient.
- The workspace still provides authoritative context/role display from backend responses, tenant-scoped reads, authorized creates and distinct entitlement denial. Organization selection remains a request only.
- Authorized organization switching, frontend state reset/isolation and stale response rejection remain intact; foreign-tenant and denied operations remain blocked.
- Error correlation and safe messages are preserved. No credentials, signing material, identity authority or arbitrary destination is exposed to React.

Inspect whether tests could pass with a reject-all or deny-all implementation. Require positive read/create evidence alongside negative isolation and entitlement cases, and inspect persisted state or runtime evidence where available. The current local frontend tests use an IPC test double; do not represent those assertions as native transport runtime proof. The current artifact scan is marker-based, not a general binary proof.

## Required outcome

Disclose your model/build if available, session provenance, previous participation and evidence limitations. Prior S02/S03 review participation and unavailable model/session identifiers must be stated accurately; do not claim human review or certification. Confirm the exact source and handoff revisions and current CI outcome. Keep independent evidence distinct from implementation-session reports.

Return: S04-F01 disposition; assessment of the visual correction and production boundary; exact source/tests; reproduction evidence; regressions; remaining blockers; and an explicit GOV-001 technical verdict. Give a separate finding disposition for each concrete issue. Do not mark S04-F01 `VERIFIED CLOSED` in repository records. Do not accept S04 or P01, claim human certification or production security readiness, or authorize S05/P02.

The broad prompt from the earlier full S04 review is preserved below for historical reference only. It does not expand this focused follow-up assignment.

---

## Historical full S04 review prompt - reference only

You are the separate AI security reviewer under GOV-001. You must not have participated in the S04 implementation, remediation or validation being reviewed. If you did participate, disclose that fact and do not present this session as independent. Record your model, session provenance, prior participation and limitations. The implementation session's self-review or validation report is not independent approval.

## Exact review target

Repository: `jon-nuredini/newerasaas`

Branch: `codex/p01-s04`

Accepted main baseline: `de28c17184bc042c1a98159170403b0d4251de18`

Candidate source commit: `81cbc114f267d57dd37c66aab4b592ab1dc149f2`

Final review handoff commit: verify the current remote branch head containing this package and prompt, then record the exact revision before review.

Verify the branch, commit ancestry and remote head before review. Review the exact final published handoff revision and distinguish its source candidate from documentation-only handoff changes. Inspect the full scoped diff against accepted main, not only the files or claims listed here.

## Required context

Read `AGENTS.md`, `docs/quality/QUALITY_STRATEGY.md`, `docs/roadmap/P01_FOUNDATION_SPEC_DRAFT.md`, `docs/architecture/CORE_CONTRACTS.md`, relevant approved ADRs including ADR-006 and ADR-009, the applicable founder decision in `harness/FOUNDER_APPROVALS.md`, `harness/BUILD_STATUS.md`, and these S04 documents:

- `harness/S04_SECURITY_DESIGN.md` if present in the final branch; otherwise follow ADR-009 and the approved P01 S04 requirements without inventing a missing security specification.
- `harness/S04_VALIDATION_REPORT.md`
- `harness/S04_INDEPENDENT_REVIEW_PACKAGE.md`
- this prompt, `harness/S04_REVIEWER_PROMPT.md`

Inspect the actual implementation, migrations/policies/privileges, CI definitions, lockfiles, test assertions and built artifact evidence. Do not treat the package or any PASS label as proof. Preserve the accepted S02 and S03 dispositions unless concrete evidence demonstrates a regression.

## Adversarial review

Challenge each boundary with concrete, reachable failure scenarios and inspect the exact code, tests and execution evidence.

### 1. Endpoint identity and TLS

- Determine exactly how the local supervisor creates the ephemeral CA and server leaf, which process holds each private key, and how the public trust root reaches Rust.
- Verify the initial trust establishment. Determine whether the native app receives its pin through a trusted parent process or learns identity from the network listener.
- Verify CA and server-leaf constraints, IP subject alternative name, expiry, validation behavior, redirects, proxy use, hostname checks, TLS versions and certificate substitution resistance.
- Attempt an unrelated process on the fixed loopback port, an impostor certificate, a wrong but syntactically valid certificate, plaintext, expired certificates and restarted backends.
- Establish whether bootstrap or bearer credentials can be sent before successful TLS identity verification. Distinguish authenticated endpoint identity from encrypted communication.
- Inspect any race or restart behavior that could preserve or replace trust unexpectedly.

### 2. Credential lifecycle and leakage

- Trace the database password, bootstrap secret, signing key, CA private key, leaf key, bearer token and public CA through generation, process handoff, process environment/stdin, storage, runtime use and cleanup.
- Check command-line arguments, frontend environment, WebView state, persistent preferences, source maps, logs, exception paths, process restarts and production artifacts for credential exposure.
- Verify bootstrap credential lifetime and issuer throttling, signed session issuer/audience/expiry and 600-second maximum, native cached-session expiry, invalidation and renewal behavior.
- Reproduce backend restart and session recovery behavior. Challenge malformed or partial credential input and absent/invalid endpoint pins.
- Evaluate same-user process access, local administrator and operating-system compromise only within the documented trust model. Do not claim defenses the code does not implement.

### 3. Native IPC and API authorization

- Enumerate every Tauri command and capability available to each window. Confirm the frontend cannot choose arbitrary hosts, URL paths, authorization headers, identity, role, entitlement or tenant authority.
- Attempt malformed selectors, unexpected fields, unsupported organization IDs, cross-tenant record identifiers, direct command invocation and frontend-supplied authorization overrides.
- Verify server-authoritative actor, membership, role, entitlement, tenant checks and execution-time authorization, plus RLS and the restricted database application role.
- Verify positive authorized reads and creates for both synthetic tenants, persisted ownership and state after denied operations. Test foreign-tenant denial and a separate denied/unknown entitlement. HTTP response codes alone are insufficient.
- Challenge stale responses during organization switches and ensure prior-tenant data cannot appear in the new workspace.
- Confirm no automatic retry can duplicate non-idempotent creation.

### 4. Logging, audit, errors and recovery

- Trace correlation identifiers across incoming requests, trusted context, authorization outcomes, application operations, audit events, diagnostics and desktop errors. Test untrusted inbound correlation IDs.
- Inspect the audit schema and redaction behavior for authorization headers, bearer tokens, passwords, signing material, DSNs, sensitive request values and exceptions. Verify a synthetic seeded secret is absent from actual logs and errors while safe diagnostic context remains useful.
- Check whether unexpected framework validation errors or transport failures reveal request values, exception details or tenant existence.
- Interrupt and restart the backend, expire credentials, force malformed responses and timeouts, and check bounded retry and cancellation behavior. Confirm writes are not retried unsafely.
- Determine explicitly whether audit retention is durable or log-only; do not treat a future obligation as implemented.

### 5. Production separation and regressions

- Verify that development authentication, test issuer, signing/bootstrap material, protected S04 routes and debug IPC commands are absent from production artifacts and backend archives.
- Inspect release versus debug compilation and packaging conditions, CSP, Tauri capabilities, source archive allowlist and artifact scan coverage.
- Review all changes touching S02/S03 code and tests. Confirm that observability additions preserve authentication, authorization, entitlement, role, transaction, RLS, privilege, migration, identifier isolation and safe-error contracts.
- Review pinned dependency versions, advisory results, CI workflow triggers, runner assumptions, action references, secrets handling, cleanup and exact workflow-run revisions.
- Report a material regression only with a concrete failure mechanism and evidence. Do not add unrelated requirements or redesign the approved architecture.

## Independent runtime validation

Where the environment permits, reproduce meaningful positive and negative cases using actual PostgreSQL 17.12, restricted application credentials and disposable synthetic resources. Preserve the persistent S02/S04 data and existing PostgreSQL 17.9 service. Re-run the S02/S03 regression coverage, S04 PostgreSQL suite, frontend tests, Rust tests, dependency checks and artifact exclusion checks against the exact candidate revision.

Inspect test assertions for vacuous success. Challenge the tests by showing whether reject-all authentication, deny-all database operations, stale state, failed writes or rejected operations with side effects could still pass. Inspect actual persisted state for authorized and denied operations. If a check cannot be reproduced, state why and do not claim it passed.

## Findings and verdict

For every finding, report:

- Finding ID and severity.
- Exact source location and affected revision.
- Concrete failure or attack mechanism and preconditions.
- Reproduction steps and observed evidence.
- Security impact.
- Required correction or evidence.
- Blocking or non-blocking status.
- Confidence and remaining uncertainty.

Separate implementation defects, residual design limitations, missing evidence and future production obligations. Record test counts and commands, exact CI run IDs, actual runner images, any tool or environment limitations and whether a result was independently reproduced.

Return one GOV-001 verdict: `APPROVE`, `REQUIRE CHANGES`, `REJECT` or `BLOCKED`. State whether the recommendation is limited to the S04 technical implementation. Do not mark S04 or P01 accepted, authorize P02, claim human review, external certification or production security readiness. Founder acceptance remains a separate decision.
