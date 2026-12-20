# P01-S04 Independent Implementation Security Review Prompt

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
