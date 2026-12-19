# P01-S02 security specification

**Status:** Revised proposal for independent review and founder approval. F05 acceptance coverage has been revised for targeted verification. Implementation is NOT authorized. Founder approved the architectural direction only. S01 application baseline 1ee71f19eef9ab45a9802812e69cc2630910ccc4 passed; closure documentation 397d075c0932dd57d1f1077f0a99c42f8380a8fd. P01 remains R4.

## Scope and boundaries

S02 introduces real PostgreSQL migrations, isolated roles, synthetic organizations, actors and memberships, verified test sessions and tenant-context enforcement. Keep FastAPI a single deployment. S03 implements protected business read/create and independent role/entitlement decisions. S04 adds workspace and audit correlation. No production identity, billing, AI, general SQL endpoint or business features in S02.

## Identity and session lifecycle

Use PyJWT with HS256 only. Generate a cryptographically random 32-byte or longer key per isolated test run using the operating system CSPRNG. Keep it in process memory or an ephemeral secret environment variable shared only with the test issuer and backend. Never commit, log or send it to the desktop. Restart with a new key to invalidate all test sessions. No refresh tokens.

A test-only fixture issuer creates tokens for seeded actor UUIDs. Claims are sub, iss, aud, iat, nbf, exp and random jti. Use fixed issuer and audience identifiers for this environment, a maximum 10-minute lifetime and zero clock leeway in tests. Validate signature with an explicit HS256 allowlist, required claims, types, expiry, not-before, issued-at and maximum lifetime. Reject malformed tokens, unexpected algorithms and unknown actors. Never select keys from token-controlled URLs or headers. Tokens are bearer credentials and can be replayed until expiry or key rotation. Per-token revocation is deferred; active actor and membership are checked on every protected request.

### Production exclusion and session limits
Use separate composition roots and build allowlists. The production artifact excludes both the test issuer and test verifier and has no import path, provider switch or fallback to either. Until a production identity adapter is approved, protected production routes remain disabled and startup rejects attempts to configure test authentication. Test mode requires explicit isolated deployment and key configuration; absence fails closed. Only test harnesses receive signed test credentials. Production artifact tests inspect contents, start the built artifact with test environment variables and send valid test tokens, expecting no protected access.

Bound bearer input to 4096 bytes before parsing. Require integer time claims with iat <= nbf < exp, exp - iat <= 600 seconds and no future iat or nbf. Reject missing or malformed claims and unsupported algorithms. Live bearer tokens can be replayed until expiry or key rotation. Per-token revocation is deferred. Recheck active actor, organization and membership on every request. Already-running requests may retain a prior decision. S03 must define and test execution-time revocation and concurrency rules before sensitive writes.

## Tenant context and API contract

Proposed internal validation route GET /v1/organizations/{organization_id}/context accepts a bearer session. It returns only verified actor ID, organization ID and membership role for the selected active membership. This test-facing route demonstrates context, not business operations. Treat path IDs as selectors and ignore authority headers. Resolve the verified actor from the token, then active membership from the database on every request. Use immutable server-created context for subsequent policy checks. Future tools receive that context from the backend and cannot supply or override identity, tenant or permissions.

Return 401 for missing or invalid authentication, 404 for unknown or inaccessible organization, and 422 for malformed UUID input. Use generic error codes and a correlation ID, never raw exceptions or token contents. Protected operations must fail closed on database or policy failure with a safe 503. No business data or write is returned or performed before authorization; narrowly scoped identity and membership lookups are permitted to establish authority. Do not expose this endpoint as a production identity provider.

## Schema and roles

Use PostgreSQL 17.12 as the proposed patch baseline. UUID primary keys, snake_case names, UTC timestamptz and named constraints. Actors have id and active state. Organizations have id and active state. Memberships have organization_id, actor_id, role and active state, a unique organization/actor pair and foreign keys to both parents. Limit roles to owner, employee and denied. Add minimal synthetic tenant records for isolation tests with non-null organization_id, unique (organization_id, id) and composite foreign keys for tenant-owned references. Do not use unscoped foreign keys for tenant-owned relations.

Bootstrap administrator creates roles, database and grants outside the app. Migration role owns the application schema and objects, may perform DDL and manage grants, and is never used by the app. Application role has CONNECT, schema USAGE, and only required table SELECT or fixture-specific DML grants. No ownership, CREATE, TRUNCATE, superuser, replication, BYPASSRLS, role membership or grant option. Revoke public schema creation and unnecessary PUBLIC privileges. Keep bootstrap and migration credentials separate from application DSNs. Synthetic fixture loading uses a separate controlled setup path.

## Row security and transactions

Enable and FORCE ROW LEVEL SECURITY on tenant-owned tables and memberships. Use explicit policies with USING and WITH CHECK for applicable operations. Missing or empty context must yield no matching rows and reject writes. Scope membership SELECT to a verified actor context; validate active membership before setting organization context. Restrict writes to the selected organization, and never grant membership mutation to the ordinary application role. Restrict organization lookup to verified memberships. Global actor lookup is narrow and must not expose a directory.

### Pool lifecycle
Use one database transaction per protected request. Initialize both actor and organization settings to empty with transaction-local set_config on every transaction, then set the verified actor and authorized organization in order. Bind parameters; never interpolate values. Commit only on success and roll back on error or cancellation.

Require a clean physical connection at checkout and return. Use a SQLAlchemy pool reset hook that first rolls back, then executes PostgreSQL DISCARD ALL outside a transaction using a controlled autocommit connection. Disable psycopg automatic prepared statements for this pool. Restore driver settings and verify empty context and default role before reuse. Invalidate and physically close the connection if reset, verification, cancellation cleanup or connection state is uncertain. Never return an in-flight connection. Test the hook with a single physical connection and deliberately committed session-level contamination. SET LOCAL alone restores the prior session setting at transaction end; ordinary rollback is insufficient.

RLS protects against missing predicates, not a compromised application role that can set its own context. A privileged administrator can bypass policies. A table owner can change policies even with FORCE enabled. Keep ownership and privileges separate and test actual role attributes. Composite constraints prevent cross-tenant references.

## Migrations and recovery

### Schema migrations
Use Alembic with explicit reviewed revisions and SQL for grants and policies. Run a separate migration command with migration credentials, never at app startup. Serialize with a database advisory lock held for the migration lifecycle. Schema objects are owned by the migration role; application credentials cannot assume it. Apply transactional DDL, grants, policies and revision updates atomically where supported. Inject failure and verify unchanged schema, grants, policies, data and revision before retry.

### Data migrations
Forced RLS applies to the owner unless a bypass role is used. For a reviewed backfill, the migration owner may add a temporary owner-only policy for the specific table inside an exclusive locked transaction. Keep FORCE enabled, perform the bounded backfill, remove the temporary policy and verify the exact original policies before commit. No other session may observe the temporary policy. Use an exclusive table lock to prevent concurrent access during this operation. Do not grant BYPASSRLS to the application or persist a bypass. Record affected counts and validate tenant constraints. On failure roll back the entire transaction. Privileged credentials are supplied only to the separate migration process.

### Nontransactional operations
Exclude nontransactional DDL from ordinary revisions. Any exception requires an approved maintenance plan, separate execution, checkpointed state, preflight and postflight policy checks, and tested restore or forward repair. Do not mark a revision complete until verification succeeds. Destructive changes require tested backup/restore or forward repair; downgrades cannot recover lost data.

## Configuration and secrets

Use explicit environment configuration for application DSN, migration DSN and test key. Do not provide insecure production defaults. Keep secrets out of source, frontend bundles, command output, logs and CI artifacts. Use loopback-only database binding for local tests and isolated ephemeral CI databases. Remote TLS and certificate validation are required for future hosted database connections. Never put database credentials in the desktop. Redact connection strings and authorization headers.

## Environment and dependencies

Prefer containerized PostgreSQL on Windows when an approved container runtime is already available. Pin postgres:17.12-trixie by verified image digest before first execution. Use an ephemeral named test database and loopback port binding. Do not install Docker or enable virtualization without approval. Native PostgreSQL 17.12 is an alternative with isolated cluster, explicit roles and documented cleanup; it has more host configuration drift. Keep the Windows native CI job and add a separate Linux PostgreSQL service job. Confirm CI cost/access policy before enabling it.

Inspected shell on Windows build 26300.10253. Python 3.13.12, Node 24.13.1, Rust/Cargo 1.93.1 are available. docker, podman, psql and pg_ctl were not on PATH. CIM OS details were unavailable in the sandbox. No installation or database execution occurred.

Proposed exact direct dependency pins are SQLAlchemy 2.0.59, psycopg[binary] 3.3.10, Alembic 1.20.1 and PyJWT 2.15.1. These are candidate releases, not a verified compatible lock. Before implementation resolve the complete transitive lock on Python 3.13 Windows and CI Linux, check advisories and run import, migration and integration tests. Preserve existing baseline pins unless compatibility or security requires a reviewed change.

Release references https://www.postgresql.org/docs/release/17.12/ and https://hub.docker.com/_/postgres and PyPI project pages https://pypi.org/project/SQLAlchemy/2.0.59/ , https://pypi.org/project/psycopg/3.3.10/ , https://pypi.org/project/alembic/1.20.1/ , https://pypi.org/project/PyJWT/2.15.1/ .

## Security acceptance and evidence

The revised acceptance matrix below supersedes the original proposed test list. Assert responses and database state with actual application credentials and synthetic tenants A and B. Preserve commands, versions, revision and redacted results.

These tests cover AC02 and AC03 foundations. S03 completes role/entitlement action tests, S04 completes audit evidence. Full AC01-AC04 and independent R4 review remain required at P01 exit. Define startup, resource, CI and recovery budgets with the founder before readiness testing.

## Threat model and review

Untrusted desktop inputs, identifiers, tokens and future model proposals may be forged or replayed. Attackers may exploit missing predicates, pooled state, privilege escalation or incomplete migrations. Trust backend verification, key custody and database administration. A compromised host, stolen live token or compromised backend can defeat relevant controls. RLS session variables are not cryptographic tenant identity. Token revocation before expiry and production identity remain future decisions.

The independent qualified reviewer must challenge token validation and production exclusion, actor bootstrap lookup, RLS policy coverage, grants and ownership, pool cleanup, migration recovery and negative tests. Record reviewer identity, findings and explicit design disposition. Founder approval of this exact design and environment, plus separate S02 implementation authorization, remain required. A subsequent independent code/evidence review and human approval are mandatory for R4 readiness. This document is implementer preparation, not independent review.

Policy references docs/quality/QUALITY_STRATEGY.md sections 2, 3, 5, 10, 13 and 15; docs/roadmap/P01_FOUNDATION_SPEC_DRAFT.md sections 3, 4, 6 and 8; ADR-004, ADR-005, ADR-006 and docs/architecture/CORE_CONTRACTS.md. Record material architectural deviations through the ADR process.

## Proposed implementation sequence

1. Confirm environment, pins, role bootstrap and security approvals.
2. Add persistence configuration, schema, migrations and isolated role setup under services/backend.
3. Add identity/session verification and authorization/membership modules with a server-created context.
4. Add synthetic fixtures and real PostgreSQL adversarial integration tests under services/backend/tests.
5. Preserve Windows CI and add isolated Linux database CI. Run regression, document evidence and request independent R4 review.

No S02 application code, tools, credentials, database or CI configuration is created by this design.

Membership revocation applies to the next request after the revocation commits. In-flight transactions may retain a prior decision; define rechecks and locking for sensitive writes in S03. No immediate cancellation of already committed operations is guaranteed.

## Policy evaluation details

After cryptographic token verification, set app.actor_id transaction-locally from the verified subject. Actor SELECT is limited to that ID; require an active actor. Membership SELECT permits only rows for that actor. Verify the selected active organization and membership, then set app.organization_id transaction-locally. Organization SELECT is limited to the verified active membership. Avoid recursive policies by keeping membership SELECT dependent only on actor context. Tenant record USING and WITH CHECK require a matching organization context AND an active membership for the actor context in that organization, with active actor and organization. Apply the same rule to all tenant tables and operations. Missing, empty, malformed, mismatched or inactive context denies access. Validate context as UUID before use; malformed settings must deny or abort without returning rows. Use membership SELECT policies dependent only on actor context, actor SELECT limited to self, and organization SELECT through active membership. Avoid circular policy dependencies. Prefer invoker queries and no privileged helper functions. If a helper becomes necessary, require separate review of a narrowly scoped owner, fixed search_path, revoked PUBLIC execution and explicit grants. Only bootstrap/migration roles may modify identity and membership fixtures. Test the policies under the actual application role, including missing settings and reused connections.

Use READ COMMITTED for the initial request transaction and re-evaluate membership on every request. Future sensitive writes require an explicit concurrency and revocation policy before implementation. A role able to set arbitrary context can impersonate another actor at the SQL layer; prevent direct application-role access outside the trusted backend.

## Future agent execution invariant

The trusted backend creates immutable authorization context from verified identity and current membership. Model arguments cannot override actor, tenant or permissions. Every future agent action must independently recheck authorization, entitlement and domain invariants at execution, including approval binding for sensitive actions. S03 validates action-time revocation and policy boundaries; the agent integration milestone must test malicious argument overrides before release. No agent functionality is authorized in S02.

## Credential transport gate

S02 credentials remain in isolated test harnesses. Do not send bearer credentials from the desktop to the loopback service. Before credential-bearing desktop integration, the relevant future slice must establish and validate trusted endpoint identity and authenticated transport under ADR-006. Loopback, CSP and CORS do not authenticate a server.

## Revised acceptance matrix

All tests require actual PostgreSQL application-role behavior and state assertions where applicable. No test result is claimed yet.

Security rejection tests alone cannot establish functional correctness. Each protected S02 capability must demonstrate successful authorized behavior alongside unauthorized rejection. Assert authoritative values and persisted or unchanged database state where applicable, beyond HTTP status codes. Synthetic isolation writes are test fixtures only and do not introduce business operations.

| ID | Required evidence |
|---|---|
| S02-01 | Authenticate a valid signed session. Assert the verified actor matches the seeded actor and the selected organization and membership role match authoritative database records. Reject malformed, oversized, unsigned, forged, wrong-algorithm, wrong-audience, wrong-issuer, missing-required-claim, expired, future, incoherent lifetime and over-600-second lifetime tokens. |
| S02-02 | Resolve the authorized organization for an active actor with active membership. Assert actor and membership bootstrap succeeds without RLS recursion. Show an initially valid session succeeds, then the same session is rejected on the next request after membership revocation commits. Reject disabled actors, inactive organizations, revoked memberships, foreign selectors and forged authority headers. |
| S02-03 | With actual application-role PostgreSQL credentials, assert tenant A and tenant B each read their authorized synthetic records. Assert permitted synthetic writes succeed and persist the expected state within the authorized tenant. Deny cross-tenant reads and writes; verify rejected writes produce no unauthorized database changes. Deny missing, malformed, mismatched and inactive membership contexts for SELECT and writes. Verify composite foreign keys and tenant-aware USING/WITH CHECK. |
| S02-04 | Inspect effective grants, role inheritance, ownership and FORCE flags. Deny application DDL, role escalation, policy changes and bypass. |
| S02-05 | Contaminate a pooled physical connection with committed session settings. Verify reset or disposal after commit, rollback, cancellation, timeout and connection failure. No stale context is accepted. |
| S02-06 | Test empty and prior migrations, controlled backfill under FORCE, failure rollback of schema/grants/policies/revision, lock contention and retry. Verify nontransactional exception recovery separately if introduced. |
| S02-07 | Inspect production artifact for absence of issuer/verifier. Start with test environment variables and attempt test credentials. No protected access; reject unsafe configuration. Verify secret redaction. |
| S02-08 | Preserve Windows native CI and run real PostgreSQL integration tests with effective application grants. |

Design corrections require independent reviewer verification. See harness/S02_FINDINGS_RESOLUTION.md. No runtime validation or reviewer closure is claimed.
