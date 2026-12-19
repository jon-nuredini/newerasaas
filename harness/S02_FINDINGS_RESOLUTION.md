# S02 security findings resolution record

Review input: b8502946ee51680b6832af9b97bf2a3f4efe5f44, technical recommendation REQUIRE CHANGES. Founder accepted findings as technical input. The prior AI-assisted critique does not satisfy qualified independent review. All statuses below describe design edits only. No runtime checks or reviewer closure have occurred.

## S02-F01

- Original severity and mechanism: High, blocking. Production could select a test verifier if configuration enables it.
- Correction: Separate production composition and artifact allowlists exclude issuer and verifier. Reject unsafe configuration and disable protected production routes until real identity exists.
- Specification: S02_SECURITY_DESIGN.md, Identity and session lifecycle, Production exclusion and session limits.
- Tests: S02-07, production artifact inspection and valid test token rejection under hostile configuration.
- Residual risk: Build or deployment mispackaging.
- Reviewer verification: Inspect artifact boundary and negative test design.
- Status: DESIGN CORRECTED, verification pending.

## S02-F02

- Original severity and mechanism: High, blocking. An organization-only RLS predicate could accept a mismatched actor and tenant.
- Correction: Tenant policies require active actor, organization and membership as well as matching context. Use nonrecursive actor-scoped membership lookup, invoker queries, repository predicates and composite constraints.
- Specification: S02_SECURITY_DESIGN.md, Row security and transactions, Policy evaluation details.
- Tests: S02-02, S02-03, S02-04.
- Residual risk: A compromised backend or SQL role can forge mutable context settings.
- Reviewer verification: Challenge policy recursion, all operation policies, missing context and actual grants.
- Status: DESIGN CORRECTED, verification pending.

## S02-F03

- Original severity and mechanism: High, blocking. Session-level settings may survive transaction-local settings and pool rollback.
- Correction: Initialize both contexts on each transaction, reset physical connections with DISCARD ALL outside transactions, verify baseline and invalidate on uncertain cleanup.
- Specification: S02_SECURITY_DESIGN.md, Row security and transactions, Pool lifecycle.
- Tests: S02-05, deliberate committed contamination, cancellation, timeout and connection failure.
- Residual risk: Driver reset behavior and cancellation races require real integration tests.
- Reviewer verification: Inspect driver reset lifecycle, autocommit and invalidation paths.
- Status: DESIGN CORRECTED, verification pending.

## S02-F04

- Original severity and mechanism: Medium, blocking. Forced RLS can prevent owner backfills, encouraging unsafe privilege changes.
- Correction: Separate schema and data migration procedures, exclusive locked owner-only temporary policy for bounded backfills, restore policies before commit, rollback and explicit nontransactional recovery.
- Specification: S02_SECURITY_DESIGN.md, Migrations and recovery, Schema migrations, Data migrations, Nontransactional operations.
- Tests: S02-06, S02-04.
- Residual risk: Destructive or nontransactional changes require separate tested recovery.
- Reviewer verification: Check ownership, lock scope, policy restoration and revision atomicity.
- Status: DESIGN CORRECTED, verification pending.

## S02-F05

- Original severity and mechanism: Medium, blocking. Acceptance tests omitted inactive identities, polluted connections and production packaging cases. Targeted AI-assisted verification also found that the revised matrix could pass if all authentication or tenant access were denied.
- Correction: Expand negative cases and require real PostgreSQL state, effective grants and artifact evidence. Add the S02 acceptance invariant that each protected capability demonstrates authorized success alongside denial, with authoritative values and persisted or unchanged state.
- Specification: S02_SECURITY_DESIGN.md, Revised acceptance matrix.
- Tests: S02-01 requires valid session and authoritative actor, organization and role matches, plus wrong issuer, missing claims and lifetime over 600 seconds rejection. S02-02 requires successful nonrecursive bootstrap and rejection of the same session after committed membership revocation. S02-03 requires authorized reads for A and B, persisted permitted synthetic writes and unchanged state after denied writes. Existing negative cases and S02-04 through S02-08 remain required.
- Residual risk: Test design does not establish runtime behavior.
- Reviewer verification: Verify the positive and negative assertions against S02-01 through S02-03, including actual application-role state checks and the prohibition on business operations.
- Status: DESIGN CORRECTED for targeted F05 verification, pending independent review.

## S02-F06

- Original severity and mechanism: Medium, nonblocking for isolated synthetic reads. Bearer replay and in-flight revocation can allow temporary access.
- Correction: Bound token size and lifetime; document replay and per-request membership checks. S03 must validate execution-time revocation for sensitive writes.
- Specification: S02_SECURITY_DESIGN.md, Production exclusion and session limits, Policy evaluation details.
- Tests: S02-01, S02-02; S03 concurrency and revocation gate.
- Residual risk: Live stolen tokens remain usable until expiry or key rotation.
- Reviewer verification: Confirm lifetime rules and future write gate.
- Status: DESIGN CORRECTED, verification pending.

## S02-F07

- Original severity and mechanism: Medium, nonblocking for S02. Future model arguments could override authorization.
- Correction: Immutable trusted backend context and execution-time authorization, entitlement and domain checks are mandatory.
- Specification: S02_SECURITY_DESIGN.md, Future agent execution invariant; docs/architecture/CORE_CONTRACTS.md, Execution invariant.
- Tests: S03 action enforcement and later agent integration adversarial override tests.
- Residual risk: Future tool implementations may bypass the trusted dispatcher.
- Reviewer verification: Confirm authority cannot originate in model arguments and assign tests to the agent milestone.
- Status: DESIGN CORRECTED, verification pending.

## S02-F08

- Original severity and mechanism: Low, nonblocking for isolated test use. A local listener could impersonate the backend and capture desktop bearer tokens.
- Correction: Restrict S02 tokens to test harnesses. Require authenticated transport and endpoint identity before credential-bearing desktop integration.
- Specification: S02_SECURITY_DESIGN.md, Credential transport gate; ADR-006.
- Tests: S02 harness-only credential use; future desktop integration must test impersonation and endpoint authentication.
- Residual risk: Loopback and CORS do not authenticate the service.
- Reviewer verification: Confirm no desktop token flow in S02 and validate the future gate.
- Status: DESIGN CORRECTED, verification pending.

## Closure authority

The qualified independent reviewer records verification and disposition against the revised commit. Only that review can establish VERIFIED CLOSED for design findings. Runtime evidence and founder authorization remain separate gates. No implementation approval is granted here.

## Implementation remediation for R01 and R02

The founder accepted the implementation-agent self-review findings against handoff d6f50c47416ebfa30c2b466a946db484ebdc2699. The assessment was not independent under GOV-001. Corrections are implemented at `4f0db5f40e2950e1ec14b03988e5f76b948b5042` and await separate review.

| Finding | Related findings | Failure and correction | Evidence | Status |
|---|---|---|---|---|
| R01 | F02, F05 | Explicit grants and default ACLs could retain CREATE or TRUNCATE. Bootstrap and migration now check effective privileges, ownership, grant options, role membership, parameter privileges, public and default ACLs, and FORCE flags. Unsafe state fails closed. | `tests/test_s02_remediation.py` privilege drift, default ACL, ownership and migration rollback cases | IMPLEMENTED, independently unverified |
| R02 | F04, F05 | A caught callback exception could commit the temporary owner policy and partial data. A nested transaction rolls back both on failure. The exclusive lock and outer migration transaction remain in force on success. | `tests/test_s02_remediation.py` caught Python and database errors, outer rollback; existing successful backfill test | IMPLEMENTED, independently unverified |

F02, F04 and F05 require review of the corrected implementation and evidence. No finding is VERIFIED CLOSED.

## RLS policy integrity remediation

The founder accepted the independent review of `4f0db5f40e2950e1ec14b03988e5f76b948b5042` and handoff `b4649f87417438df110a530f062b164142e4b60c`. The accepted review verified closure of R01, R02, F01, F03 and F04. Preserve that review evidence. F02 and F05 remain blocking pending separate verification of the correction below.

| Finding | Mechanism | Correction and evidence | Status |
|---|---|---|---|
| F02 | An extra permissive policy or changed predicate could expose tenant rows while the previous verifier checked only privileges and RLS flags. | Revision-specific catalog comparison in `s02/policy_integrity.py` and `s02/policy_contracts/0001_security.json`; bootstrap and migrations reject drift. | IMPLEMENTED, pending independent verification |
| F05 | Acceptance did not require rejection of actual policy definition drift. | `tests/test_s02_policy_integrity.py` challenges policy set, roles, commands, mode, predicates and residual backfill policies, including rollback and actual cross-tenant exposure on the defective baseline. | IMPLEMENTED, pending independent verification |

The implementation revision is `db2a8c35ec227a9c84c20f97f21559003300d991`. These corrections have implementation-agent validation only. F06-F08 retain their documented limitations and future gates.

## Accepted independent implementation review

The founder accepted the independent AI security review under GOV-001. Its technical verdict is APPROVE for implementation revision `db2a8c35ec227a9c84c20f97f21559003300d991`, with handoff `12f21f8c2373242e7bc98f4675ec2e3206258035`. Reviewer provenance is recorded from the founder's acceptance: the reviewer participated in prior independent reviews, did not participate in implementation or remediation, and exact model/session identifiers were unavailable. The reported review evidence is 47 passed tests and six additional adversarial probes. The acceptance record available here does not enumerate the six probes, so no probe details are inferred.

| Item | Accepted disposition | Evidence and scope |
|---|---|---|
| F01-F05 | VERIFIED CLOSED | Accepted independent review of the implementation and its runtime evidence; 47 independently passed tests and six additional probes reported by the founder. |
| R01, R02 | VERIFIED CLOSED | Accepted independent verification of privilege invariants and transactional backfill atomicity, in addition to the S02 regression evidence. |
| F06 | ADEQUATE WITHIN CURRENT SCOPE | Bearer replay remains possible until expiry and in-flight authorization decisions retain the documented boundary. |
| F07 | DEFERRED FUTURE-PHASE OBLIGATION | Future agent operations must use trusted backend identity and execution-time authorization. |
| F08 | ADEQUATE WITHIN CURRENT SCOPE | S02 has no desktop bearer-token flow. Any future credential-bearing desktop integration requires authenticated transport and endpoint identity. |

The independent review is internal AI technical evidence. It is not human approval, external certification or proof of production security. Historical review states above remain as records of their original dates and are superseded only by this accepted disposition at the stated revision.
