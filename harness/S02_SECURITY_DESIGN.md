# P01-S02 security specification

**Status:** Finalized proposal for independent review and founder approval. Implementation is NOT authorized. Founder approved the architectural direction only. S01 application baseline 1ee71f19eef9ab45a9802812e69cc2630910ccc4 passed; closure documentation 397d075c0932dd57d1f1077f0a99c42f8380a8fd. P01 remains R4.

## Scope and boundaries

S02 introduces real PostgreSQL migrations, isolated roles, synthetic organizations, actors and memberships, verified test sessions and tenant-context enforcement. Keep FastAPI a single deployment. S03 implements protected business read/create and independent role/entitlement decisions. S04 adds workspace and audit correlation. No production identity, billing, AI, general SQL endpoint or business features in S02.

## Identity and session lifecycle

Use PyJWT with HS256 only. Generate a cryptographically random 32-byte or longer key per isolated test run using the operating system CSPRNG. Keep it in process memory or an ephemeral secret environment variable shared only with the test issuer and backend. Never commit, log or send it to the desktop. Restart with a new key to invalidate all test sessions. No refresh tokens.

A test-only fixture issuer creates tokens for seeded actor UUIDs. Claims are sub, iss, aud, iat, nbf, exp and random jti. Use fixed issuer and audience identifiers for this environment, a maximum 10-minute lifetime and zero clock leeway in tests. Validate signature with an explicit HS256 allowlist, required claims, types, expiry, not-before, issued-at and maximum lifetime. Reject malformed tokens, unexpected algorithms and unknown actors. Never select keys from token-controlled URLs or headers. Tokens are bearer credentials and can be replayed until expiry or key rotation. Per-token revocation is deferred; active actor and membership are checked on every protected request.

Keep issuer under test utilities, never expose a public mint endpoint. Test authentication requires explicit test/development mode plus a configured key. Missing configuration fails closed. Production startup must reject test authentication; production artifacts must exclude the issuer. Do not infer safety from an environment flag alone: require deployment separation and tests proving production configuration cannot enable the test verifier. Production identity later supplies a verified actor through the same interface.

## Tenant context and API contract

Proposed internal validation route GET /v1/organizations/{organization_id}/context accepts a bearer session. It returns only verified actor ID, organization ID and membership role for the selected active membership. This test-facing route demonstrates context, not business operations. Treat path IDs as selectors and ignore authority headers. Resolve the verified actor from the token, then active membership from the database on every request. Use immutable server-created context for subsequent policy checks. Future tools receive that context from the backend and cannot supply or override identity, tenant or permissions.

Return 401 for missing or invalid authentication, 404 for unknown or inaccessible organization, and 422 for malformed UUID input. Use generic error codes and a correlation ID, never raw exceptions or token contents. Protected operations must fail closed on database or policy failure with a safe 503. No data or write occurs before authorization. Do not expose this endpoint as a production identity provider.

## Schema and roles

Use PostgreSQL 17.12 as the proposed patch baseline. UUID primary keys, snake_case names, UTC timestamptz and named constraints. Actors have id and active state. Organizations have id and active state. Memberships have organization_id, actor_id, role and active state, a unique organization/actor pair and foreign keys to both parents. Limit roles to owner, employee and denied. Add minimal synthetic tenant records for isolation tests with non-null organization_id, unique (organization_id, id) and composite foreign keys for tenant-owned references. Do not use unscoped foreign keys for tenant-owned relations.

Bootstrap administrator creates roles, database and grants outside the app. Migration role owns the application schema and objects, may perform DDL and manage grants, and is never used by the app. Application role has CONNECT, schema USAGE, and only required table SELECT or fixture-specific DML grants. No ownership, CREATE, TRUNCATE, superuser, replication, BYPASSRLS, role membership or grant option. Revoke public schema creation and unnecessary PUBLIC privileges. Keep bootstrap and migration credentials separate from application DSNs. Synthetic fixture loading uses a separate controlled setup path.

## Row security and transactions

Enable and FORCE ROW LEVEL SECURITY on tenant-owned tables and memberships. Use explicit policies with USING and WITH CHECK for applicable operations. Missing or empty context must yield no matching rows and reject writes. Scope membership SELECT to a verified actor context; validate active membership before setting organization context. Restrict writes to the selected organization, and never grant membership mutation to the ordinary application role. Restrict organization lookup to verified memberships. Global actor lookup is narrow and must not expose a directory.

Use one database transaction per protected request. Set actor and organization context with transaction-local set_config calls and bound parameters. Never interpolate identifiers or values into SQL. Set context only after verification. Apply tenant predicates in repositories as well as database policies. Commit only on success; roll back on errors or cancellation. Return connections only after transaction completion. Test reuse after commit and rollback with a single pooled connection. Never use session-level tenant settings.

RLS protects against missing predicates, not a compromised application role that can set its own context. A privileged administrator can bypass policies. A table owner can change policies even with FORCE enabled. Keep ownership and privileges separate and test actual role attributes. Composite constraints prevent cross-tenant references.

## Migrations and recovery

Use Alembic with explicit reviewed revisions and SQL for grants and policies. Run migrations as a separate command with migration credentials, never at app startup. Serialize migration execution. Use transactional DDL where supported and document exceptions. Test upgrade from empty and a versioned prior synthetic fixture, deliberate failure before commit, unchanged revision and data after rollback, then successful retry. For destructive changes require a tested backup/restore or forward-repair plan. Do not promise automatic downgrade of lost data.

## Configuration and secrets

Use explicit environment configuration for application DSN, migration DSN and test key. Do not provide insecure production defaults. Keep secrets out of source, frontend bundles, command output, logs and CI artifacts. Use loopback-only database binding for local tests and isolated ephemeral CI databases. Remote TLS and certificate validation are required for future hosted database connections. Never put database credentials in the desktop. Redact connection strings and authorization headers.

## Environment and dependencies

Prefer containerized PostgreSQL on Windows when an approved container runtime is already available. Pin postgres:17.12-trixie by verified image digest before first execution. Use an ephemeral named test database and loopback port binding. Do not install Docker or enable virtualization without approval. Native PostgreSQL 17.12 is an alternative with isolated cluster, explicit roles and documented cleanup; it has more host configuration drift. Keep the Windows native CI job and add a separate Linux PostgreSQL service job. Confirm CI cost/access policy before enabling it.

Inspected shell on Windows build 26300.10253. Python 3.13.12, Node 24.13.1, Rust/Cargo 1.93.1 are available. docker, podman, psql and pg_ctl were not on PATH. CIM OS details were unavailable in the sandbox. No installation or database execution occurred.

Proposed exact direct dependency pins are SQLAlchemy 2.0.59, psycopg[binary] 3.3.10, Alembic 1.20.1 and PyJWT 2.15.1. These are candidate releases, not a verified compatible lock. Before implementation resolve the complete transitive lock on Python 3.13 Windows and CI Linux, check advisories and run import, migration and integration tests. Preserve existing baseline pins unless compatibility or security requires a reviewed change.

Release references https://www.postgresql.org/docs/release/17.12/ and https://hub.docker.com/_/postgres and PyPI project pages https://pypi.org/project/SQLAlchemy/2.0.59/ , https://pypi.org/project/psycopg/3.3.10/ , https://pypi.org/project/alembic/1.20.1/ , https://pypi.org/project/PyJWT/2.15.1/ .

## Security acceptance and evidence

Each proposed test must assert response and database state using the actual application role, with synthetic tenants A and B. Preserve commands, versions, revision and redacted results.

| ID | Automated test and pass rule |
|---|---|
| S02-01 | Valid signed session resolves only its active membership; missing, tampered, unsigned, wrong-algorithm, wrong-audience, expired and future-nbf tokens all return 401. |
| S02-02 | A user selecting B or supplying forged actor/role headers gets no B data; removed membership fails on the next request without token reissue. |
| S02-03 | Direct application-role SQL with absent context returns no tenant rows and rejects writes. A context cannot read or insert B rows. Cross-tenant composite references fail. |
| S02-04 | Application role cannot create or alter schema, disable RLS, assume migration role or bypass RLS. Inspect role attributes and FORCE flags. |
| S02-05 | Reuse one pooled connection for A then B after commit, rollback and cancellation. No prior context or rows remain. |
| S02-06 | Upgrade empty and prior fixture to head; inject migration failure and verify rollback, unchanged revision and successful retry. |
| S02-07 | Production-mode test auth configuration fails startup; missing key fails closed. Logs and API errors contain no token, DSN password or stack trace. |
| S02-08 | Existing Windows native build, health tests and frontend checks pass; real PostgreSQL integration suite runs in CI without privileged application credentials. |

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

After cryptographic token verification, set app.actor_id transaction-locally from the verified subject. Actor SELECT is limited to that ID; require an active actor. Membership SELECT permits only rows for that actor. Verify the selected active organization and membership, then set app.organization_id transaction-locally. Organization SELECT is limited to the verified active membership. Avoid recursive policies by keeping membership SELECT dependent only on actor context. Tenant record USING and WITH CHECK compare organization_id to the nonempty transaction-local organization context. Absent or invalid context denies access. Only bootstrap/migration roles may modify identity and membership fixtures. Test the policies under the actual application role, including missing settings and reused connections.

Use READ COMMITTED for the initial request transaction and re-evaluate membership on every request. Future sensitive writes require an explicit concurrency and revocation policy before implementation. A role able to set arbitrary context can impersonate another actor at the SQL layer; prevent direct application-role access outside the trusted backend.
