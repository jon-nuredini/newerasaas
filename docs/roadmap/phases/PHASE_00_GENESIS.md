# P00 - Product and engineering preparation

**Document:** CL-ROAD-P00  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** None  
**Anticipated risk:** Documentation only; implementation risk is classified separately.

## 1. Objective

Prepare a coherent, reviewable starting point for the new universal agent-native business platform. Define enough to build the first slice, without freezing the final product.

## 2. Target deliverables

- Core idea, product vision, final goal and product principles; general engineering rules and development workflow; root AGENTS.md routing instructions.
- Desktop platform feasibility, deployment/data boundaries and subscription entitlement direction; initial system architecture and ADRs covering repository structure, data/tenant boundaries, model adapter, tool execution and trusted UI contracts; explicit open decisions.
- Approved quality strategy, phase roadmap, status ledger, evaluation seeds and a build-ready P01 specification.

## 3. Implementation scope and sequencing

- Inspect the existing quality pack and preserve its authority.
- Describe domain-neutral concepts using rental and agency examples; identify key unknowns and the smallest useful first vertical slice.
- Confirm Windows-first working baseline and approve initial stack through ADRs, identify risks and set P01 acceptance criteria and test plan.

### Scope alignment (desktop / AI modes / subscription)

Review the consolidated documentation and complete the read-only orientation first. Then approve only necessary P00 decisions and the desktop feasibility spike if required; P01 draft is not an approval. Verify the product scope and decision register.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P00-AC01 | Product alignment | Founder reviews and approves product documents; they preserve universal adaptability, operational intelligence, BI and proactive intelligence, desktop-first scope, both AI modes and monthly subscription. |
| P00-AC02 | Engineering alignment | Architecture, authority boundaries, document precedence and initial contracts are consistent; unresolved decisions are recorded with an owner and resolution trigger. |
| P00-AC03 | Build readiness | P01 has explicit scope, acceptance criteria, required evidence and prerequisites; proposed QA policy and applicable gates have been approved. |
| P00-AC04 | Document validation | Relative references resolve in the assembled repository; no conflicting instructions, phantom commands or claims of executed application tests. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA policy section 3 documentation-only checks; inspect consistency and references. No application tests are implied. Use the validation report template at Phase level; record founder approval.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Payment processor and pricing, other clients, full production design, final model selection, visual identity, all later phase technical specifications.

## 7. Demonstration and decision checkpoint

Authorize P01 only after foundation decisions and approvals are recorded.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
