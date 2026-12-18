# P08 - Persistent company knowledge

**Document:** CL-ROAD-P08  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P07  
**Anticipated risk:** R4 (memory isolation, provenance, policy enforcement).

## 1. Objective

Add reliable organizational memory beyond the approved company configuration and audit/event substrate established earlier.

## 2. Target deliverables

- Tenant-scoped knowledge store and retrieval interface, provenance, authority, timestamps, versions, freshness and retention/deletion handling.
- Separate observations, facts, user preferences, approved policies and procedural knowledge; explicit conflict resolution.
- Controlled ingestion of synthetic company documents and conversation-derived candidates, with injection defenses and approval path.

## 3. Implementation scope and sequencing

- Implement context retrieval and corrections across sessions; use existing policy registry as authority, not retrieval ranking.
- Distinguish session context and organizational memory; verify deletion/correction across applicable retrieval stores and caches.
- Benchmark retrieval quality and model behavior with conflicting, obsolete, one-time and malicious inputs.

### Scope alignment (desktop / AI modes / subscription)

Preserve approved company knowledge when changing provider mode; apply data-routing and privacy policies to retrieval and embeddings.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P08-AC01 | Persistence | Verified facts and permitted preferences persist across sessions and are retrieved in context with provenance. |
| P08-AC02 | Policy precedence | One-time exceptions, conflicting employee statements and retrieved instructions cannot silently alter approved policy; authorized changes version correctly. |
| P08-AC03 | Privacy | Memory, files, search and derived retrieval are isolated by tenant and role; correction/deletion behavior follows the approved retention contract. |
| P08-AC04 | Quality | Repeated evaluations cover stale/conflicting/poisoned knowledge and multilingual requests; explicit uncertainty is used when knowledge cannot be verified. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA-01/02/03/04/05/06/07/08/09/10/11/13/17/18; E08/E11, E10 where supported. R4 review and approval; document retention limits and test actual retrieval paths.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Continuous fine-tuning per company, shared customer memory, silent promotion of observations to policy.

## 7. Demonstration and decision checkpoint

Demo: the agent remembers an approved business rule, distinguishes a one-time exception and safely applies a later correction.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
