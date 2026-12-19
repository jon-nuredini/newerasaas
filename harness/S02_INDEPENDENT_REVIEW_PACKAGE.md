# S02 independent security review package

**Review target:** harness/S02_SECURITY_DESIGN.md. Status is proposed, awaiting a qualified independent reviewer and founder approval. No independent review has been performed.

## Required decisions

1. Approve or reject HS256 test-only sessions, 10-minute expiry, key rotation and production exclusion. Challenge token replay, actor lookup and secret exposure.
2. Approve or reject verified membership lookup, transaction-local context, forced RLS and composite tenant constraints. Examine missing context and connection reuse. Assess the limitation that a compromised application role can set context.
3. Approve or reject the application, migration and bootstrap role grants and ownership. Confirm tests use actual application credentials and cannot escalate.
4. Approve or reject migration serialization, transactional failure and recovery evidence. Identify nontransactional operations requiring a separate recovery plan.
5. Review the proposed API errors and adversarial tests S02-01 through S02-08. Record gaps, severity, disposition and evidence needed.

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
