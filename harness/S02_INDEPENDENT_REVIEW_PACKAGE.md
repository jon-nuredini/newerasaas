# S02 independent security review package

**Review target:** harness/S02_SECURITY_DESIGN.md. Status is revised for qualified independent reviewer verification and founder approval. The founder accepted AI-assisted technical findings as input. No qualified independent review has been performed.

## Required decisions

1. Approve or reject HS256 test-only sessions, 10-minute expiry, key rotation and production exclusion. Challenge token replay, actor lookup and secret exposure.
2. Approve or reject verified membership lookup, transaction-local context, forced RLS and composite tenant constraints. Examine missing context and connection reuse. Assess the limitation that a compromised application role can set context.
3. Approve or reject the application, migration and bootstrap role grants and ownership. Confirm tests use actual application credentials and cannot escalate.
4. Approve or reject migration serialization, transactional failure and recovery evidence. Identify nontransactional operations requiring a separate recovery plan.
5. Review the revised API errors, adversarial tests S02-01 through S02-08 and S02_FINDINGS_RESOLUTION.md. Record gaps, severity, disposition and evidence needed.

## Policy and evidence

Apply QUALITY_STRATEGY.md sections 2, 3, 5, 10, 13 and 15 and P01_FOUNDATION_SPEC_DRAFT.md sections 3, 4, 6 and 8. S02 is R4 because it introduces identity, tenant isolation and migrations. Design review precedes implementation; independent code and evidence review plus human approval remain necessary for R4 readiness. This package is not approval.

## Founder decisions

Approve the exact security design after reviewer disposition, confirm an available isolated PostgreSQL environment and CI cost/access, and authorize S02 implementation separately. Agree readiness budgets and evidence retention before readiness runs. Any system installation needs separate approval. Later slices remain unauthorized.

## Reviewer record

Reviewer identity, date, scope, findings, disposition and approval are pending. Record any required design revisions before implementation. No implementation or deployment is authorized by this document.

## Environment and dependency verification

Read-only inspection found Windows 11 Pro 64-bit, build 26300, AMD64, 33,752,997,888 bytes physical RAM, WSL version 2.6.3.0 and LanmanServer running with automatic start. WSL status reported the optional component disabled. Docker was not on PATH. HypervisorPresent was true; processor virtualization and SLAT flags were false in CIM. These flags may be masked by an active hypervisor. Host virtualization readiness remains unverified. No settings were changed.

Docker's Windows WSL 2 backend requires a supported Windows edition and servicing version, WSL 2.1.5 or later, the WSL feature, automatic LanmanServer, 64-bit SLAT CPU, 8 GB RAM and BIOS virtualization. Nested virtualization is needed if virtualized. Confirm support for this Windows build and enablement with the host owner before installation. Docker Desktop professional licensing depends on organization size and revenue; verify eligibility and terms before acceptance. No license was accepted. Sources https://docs.docker.com/desktop/setup/install/windows-install/ and https://docs.docker.com/subscription-billing/desktop-license/ .

PyPI metadata confirmed availability of the four candidate pins. Windows Python 3.13 pip dry-run with existing requirements.lock and SQLAlchemy==2.0.59, psycopg[binary]==3.3.10, alembic==1.20.1, PyJWT==2.15.1 resolved successfully. A Linux x86_64 CPython 3.13 wheel-target dry-run also succeeded after including manylinux_2_28, manylinux_2_17 and manylinux2014 tags. The first restricted Linux tag attempt failed to find pydantic_core; the broader compatible tag set resolved it. No packages were installed. Resolution is not execution or runtime compatibility evidence.

OSV batch queries returned no listed vulnerabilities for the exact candidate direct packages, psycopg-binary 3.3.10, Mako 1.4.3, MarkupSafe 3.0.4, greenlet 3.5.6 and tzdata 2026.6. This point-in-time query does not prove absence of vulnerabilities. Review the complete resolved lock and image advisories before implementation. PostgreSQL 17.12 is a published security release. Verify image digest and advisories before any approved pull. Sources https://api.osv.dev/ and https://www.postgresql.org/docs/release/17.12/ and the PyPI links in the specification.

The standalone reviewer prompt is harness/S02_REVIEWER_PROMPT.md. No qualified independent review or final founder design approval has occurred.

## Remediation handoff

The previous review at b8502946ee51680b6832af9b97bf2a3f4efe5f44 returned REQUIRE CHANGES. The revised specification and findings record describe design corrections only. F01-F08 remain open for reviewer verification. Review production artifact isolation, active membership policies, pool reset, migration privileges and expanded negative tests against the exact revised commit. Record a qualified reviewer disposition before founder approval. No runtime security evidence or implementation authorization exists.

## Targeted remediation verification

Original review baseline is b8502946ee51680b6832af9b97bf2a3f4efe5f44. The revised baseline is the commit containing this handoff and S02_FINDINGS_RESOLUTION.md. Record its exact hash when checking out the review target. Review only the corrections and related regressions, using the original baseline for comparison.

| Finding | Revised specification section | Acceptance tests | Residual risk |
|---|---|---|---|
| F01 | Production exclusion and session limits | S02-07 | Artifact mispackaging |
| F02 | Row security and transactions, Policy evaluation details | S02-02, S02-03, S02-04 | Mutable database context |
| F03 | Pool lifecycle | S02-05 | Driver reset and cancellation races |
| F04 | Schema migrations, Data migrations, Nontransactional operations | S02-06, S02-04 | Nontransactional recovery |
| F05 | Revised acceptance matrix | S02-01 through S02-08 | Tests not yet executed |
| F06 | Production exclusion and session limits, Policy evaluation details | S02-01, S02-02, S03 write gate | Live token replay and in-flight requests |
| F07 | Future agent execution invariant | S03 and agent integration gates | Dispatcher bypass |
| F08 | Credential transport gate | S02 harness only, future desktop transport gate | Local service impersonation |

The qualified reviewer should independently verify each design correction, challenge the residual risks and record findings, severity, required changes and disposition. F01-F05 remain pending verification. No DESIGN CORRECTED status constitutes VERIFIED CLOSED. Runtime tests and founder authorization remain separate gates.

## Targeted F05 verification handoff

The founder accepted the AI-assisted technical findings from review of 5c4c7b54d141a5012f01f7bdda56dd4497b731d7 as remediation input. That review reported F01-F04 and F06-F08 as DESIGN ADEQUATE and F05 as PARTIALLY ADDRESSED. These are technical assessments, with qualified independent approval still pending.

Verify F05 against the revised acceptance matrix in S02_SECURITY_DESIGN.md and the S02-F05 record in S02_FINDINGS_RESOLUTION.md. Confirm S02-01 requires valid authentication and authoritative identity matches alongside all rejection cases, S02-02 requires successful bootstrap and next-request rejection after committed revocation, and S02-03 requires successful tenant reads and persisted synthetic writes alongside denied cross-tenant access and unchanged state. Confirm the local acceptance invariant prevents rejection-only success. Synthetic writes remain isolation fixtures.

Record the exact reviewed commit, reviewer identity, findings and disposition. Runtime evidence remains outstanding for S02-01 through S02-08. Qualified independent design review, founder design approval and separate implementation authorization remain pending. No finding is VERIFIED CLOSED.


## Implementation handoff under GOV-001

The preceding sections preserve the design review history. The founder subsequently approved design f484020d368a2369634b40bdf996ee2f0bb2ceb2 and authorized S02 implementation. The internal review requirement now follows GOV-001.

- Source revision: `da51f8046fab94bd55c008b0709af1757704d8ef` on `codex/p01-s02`.
- Evidence: [S02 validation report](S02_VALIDATION_REPORT.md), [security design](S02_SECURITY_DESIGN.md), [findings resolution](S02_FINDINGS_RESOLUTION.md), and [successful CI run 50489774630](https://github.com/jon-nuredini/newerasaas/actions/runs/50489774630).
- Scope: inspect actual source, migration SQL, role bootstrap, policies, production archive allowlist, test assertions, dependency lock and CI. Reproduce real PostgreSQL checks using the isolated environment.
- F01-F08 remain DESIGN ADEQUATE at design level. Implementation validation evidence is recorded separately. No finding is VERIFIED CLOSED.
- Independent implementation review: PENDING. Record reviewer identity, model, session provenance, prior participation, exact revision, findings, evidence and disposition. The implementing session cannot supply independent approval.
- Founder acceptance: PENDING after separate review. P01 phase acceptance and S03 authorization remain separate.

## R01 and R02 implementation handoff

Review `4f0db5f40e2950e1ec14b03988e5f76b948b5042` against `d6f50c47416ebfa30c2b466a946db484ebdc2699`. The founder accepted R01 and R02 as actionable findings from an implementation-agent self-review. The fixes and validation were produced by that implementation session. A separate non-participating reviewer is still required under GOV-001.

Inspect `s02/privileges.py`, bootstrap, the migration lifecycle, the backfill savepoint and `tests/test_s02_remediation.py`. Reproduce explicit and default ACL drift, denied operations and preserved tenant state. Challenge caught Python and database errors, policy restoration and outer rollback. Verify the existing S02 suite and CI evidence. Record provenance, findings, exact revision and limitations. Founder acceptance remains pending.

Source validation: [CI run 50494207556](https://github.com/jon-nuredini/newerasaas/actions/runs/50494207556) passed both Windows and Linux PostgreSQL jobs. The Linux job ran 34 tests. The handoff documents follow the source revision.

## RLS policy integrity handoff

Review source `db2a8c35ec227a9c84c20f97f21559003300d991` against `b4649f87417438df110a530f062b164142e4b60c`. The founder accepted the preceding independent review's closure of R01, R02, F01, F03 and F04. F02 and F05 remain blocking pending separate verification of this correction.

Inspect the version-controlled policy contract, catalog comparison and bootstrap and migration integration. Challenge each policy attribute, all five protected tables, unknown revisions, temporary policies and transactional rollback. Reproduce the baseline exposure and corrected tests using disposable PostgreSQL 17.12 resources. Check legitimate operations and state after rejected operations. Review the validation report and CI for the exact source revision. Record reviewer provenance and prior participation under GOV-001. Founder acceptance remains pending.

[CI run 50498263695](https://github.com/jon-nuredini/newerasaas/actions/runs/50498263695) passed on the source revision, including Linux PostgreSQL and Windows native checks. This is implementation-agent evidence.

## P01-S03 implementation review handoff (historical, accepted below)

Review `codex/p01-s03` source `200ab585b1a549516704f2e175a0f9b6d52132b2` against accepted S02 main baseline `fa8dd707a3e5f16f96cc2ead89f7ac0959fc4ae7`. Read `harness/S03_VALIDATION_REPORT.md` and inspect actual routes, permission rules, entitlement injection, production artifact behavior and PostgreSQL state assertions.

Challenge role-to-permission decisions, unknown permissions and entitlements, membership revocation between request entry and operation, client tenant and record ID manipulation, denied-operation state, error disclosure and S02 policy integrity. Verify CI run 50505370681 and reproduce the tests against PostgreSQL 17.12. The implementation's permission assumption is owner read/create, employee read, denied none. Record whether this mapping fits the approved P01 scope. Include reviewer provenance, prior participation and exact reviewed revision under GOV-001. Founder S03 acceptance and integration into `main` are pending review.

## Targeted S03-01 identifier isolation review handoff (historical, accepted below)

Review corrected source and tests at `6d7e8af97c3028fe0dd2b450f15eb553e03c1495` against defective source `200ab585b1a549516704f2e175a0f9b6d52132b2` and accepted S02 main `fa8dd707a3e5f16f96cc2ead89f7ac0959fc4ae7`. The implementation correction is commit `2b0dbb6f26c14c7ed84a190007c3e1aa095d706a`; the follow-up safe database failure test is `6d7e8af97c3028fe0dd2b450f15eb553e03c1495`. The founder accepted the independent review as actionable. The founder approved the provisional owner read/create, employee read-only and denied no-access role map for foundation scope.

Inspect the identifier-free creation contract, server-side `uuid4()` generation, pre-database request rejection and transaction use. Reproduce uniform rejection for foreign-existing, authorized-tenant-existing, fresh and malformed IDs, plus unexpected identifier field names. Verify the rejected requests execute no application SQL, leave both tenants unchanged, and that successful creations receive distinct generated IDs persisted to the authorized tenant. Challenge authorization and entitlement denials and safe database error handling. The corrected full suite passed 59 tests on PostgreSQL 17.12. CI run `50514066429` passed the 59-test restricted-role PostgreSQL suite, dependency advisory check, Windows desktop build and Windows Python checks (2 passed, 57 platform-specific tests skipped). S03-01 remains implemented and runtime-tested pending independent verification and S03 founder acceptance.

The founder reported that Daybreak access was denied during the review. Treat this as unavailable supplementary evidence, not as a passed scan or required acceptance blocker. Preserve the documented in-flight authorization boundary, future agent authorization, production authentication, authenticated desktop transport and dependency hash limitations.

## S03-01 independent review and founder acceptance record

The founder accepts the independent review under GOV-001 with technical verdict APPROVE. The reviewer examined source and tests at `6d7e8af97c3028fe0dd2b450f15eb553e03c1495`; the accepted handoff is `e795a6742bf58cdd663d6a2916b89f40b55136d5`. The reviewer had participated in previous S02 and S03 reviews, did not participate in implementation or remediation, and did not provide exact model or session identifiers.

The reviewer reports 59 independently passed PostgreSQL 17.12 tests with restricted application credentials: all 47 S02 regression tests and all 12 S03 tests. The original identifier existence leak was reproduced during the earlier independent review. The revised create contract and server-generated identifiers were independently verified. CI runs `50514066429` and `50515227573` completed successfully. Post-integration CI run `50523060251` passed on `bb9a373a7cecb4df42fa07585e32214f8b070003`. S03-01 is VERIFIED CLOSED and S03 is formally accepted within its approved scope by the founder. This does not establish P01 phase acceptance or production security certification.

The accepted branch was fast-forward integrated into `main` at `50b633dfe962b74564d279a2414629ef4d851490`. Post-integration CI is being run on the published main revision.

Residual obligations remain as recorded in `S03_VALIDATION_REPORT.md`. Daybreak was unavailable supplementary evidence, not a passed scan. The exact previously reported disposable review directory cleanup remains a separate outstanding operational obligation.
