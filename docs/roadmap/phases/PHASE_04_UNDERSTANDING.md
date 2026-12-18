# P04 - Business DNA and domain model

**Document:** CL-ROAD-P04  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P03  
**Anticipated risk:** R4 (data contracts, policy and migrations).

## 1. Objective

Represent company entities, relationships, terminology and approved rules without coupling the universal runtime to one industry.

## 2. Target deliverables

- Versioned Business DNA schema, typed entity and relationship definitions, capability catalog and policy registry.
- Configuration lifecycle: draft, validate, activate, version, migrate, restore/roll-forward; provenance and scope.
- Conversational onboarding prototype with company review; rental and digital agency packages; retail fixtures for a third challenge.

## 3. Implementation scope and sequencing

- Separate universal metadata and domain-specific constraints; use typed storage/services for critical transactional invariants instead of a universal unvalidated JSON database.
- Evolve P02/P03 contracts compatibly; create explicit adapters for business terms and relationships.
- Use structured onboarding to propose a configuration; keep activation authorized and reviewable.

### Scope alignment (desktop / AI modes / subscription)

Business DNA remains independent of inference mode; do not generate arbitrary database migrations. No tenant-specific core forks.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P04-AC01 | Domain separation | Same runtime loads rental and agency definitions; domain entities, terms and policies remain distinct; no tenant-specific branches in core orchestration. |
| P04-AC02 | Validation | Invalid types, dangling relationships, incompatible changes and unauthorized activation are rejected; approved schema/version changes have tested migration paths. |
| P04-AC03 | Onboarding | Company configuration is generated from provided inputs, reviewed and activated without inventing missing policies; existing data remains intact. |
| P04-AC04 | Provenance | Approved policies and draft observations are distinguishable; conflicting or stale policy versions cannot silently override active rules. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA-01/02/03/04/05/06/07/08/09/12/13/17/18; E08 policy representation/approval, E11, E12 partial. R4 review, migration and authorization evidence.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Arbitrary autonomous schema changes, generic workflow builder, learned policy promotion and full cross-industry production support.

## 7. Demonstration and decision checkpoint

Configure a second industry using the same core and document every required domain-specific extension.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
