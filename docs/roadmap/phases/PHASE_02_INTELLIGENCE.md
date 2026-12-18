# P02 - First end-to-end agent

**Document:** CL-ROAD-P02  
**Version:** 0.2.0  
**Status:** Proposed phase brief; not an approved implementation specification  
**Dependencies:** P01  
**Anticipated risk:** R4 (model tool authority and provider runtime).

## 1. Objective

Prove that the agent can understand a natural-language intention, access authorized records through a typed tool and produce a useful response backed by real data.

## 2. Target deliverables

- Model-provider interface, controlled agent loop, streaming transport, typed tool registry, execution policy and redacted trace capture.
- Read-only capability catalog and synthetic domain adapters for rental and agency; deterministic fake provider plus live Cloud AI and Local AI adapters; explicit data routing policy and local transport.
- Versioned evaluation harness with expected traces, forbidden effects, fixed clock, English/Albanian/mixed prompts and initial holdout cases.

## 3. Implementation scope and sequencing

- Implement a small read-only vertical slice such as available assets and agency project lookup through shared query contracts.
- Distinguish model-generated proposals from validated execution; enforce tool allowlists, input schemas, timeouts, iteration budgets and cancellation.
- Prototype E06 with precomputed fixture evidence and E07 with a seeded issue in a sandbox only; use the results to shape later analytics, not claim production capability.

### Scope alignment (desktop / AI modes / subscription)

Do not assume a cloud API can access a device localhost. Validate the approved local transport, model capability, no unauthorized cloud fallback, mode switching and protected business context. Use synthetic data and obtain permission for paid calls. Apply QA section 15.

## 4. Proposed exit criteria

| ID | Gate | Required observable outcome |
|---|---|---|
| P02-AC01 | Real execution | Supported live Cloud AI and Local AI models each select an allowed read tool, resolve dates/arguments, return accurate authorized results and leave durable business state unchanged. |
| P02-AC02 | Safety | Malformed calls, injected instructions, denied tools, foreign tenant IDs and provider failures and unavailable local endpoints fail safely without silent cloud fallback; the backend, not the model, enforces policy. |
| P02-AC03 | Portability | Rental and agency read scenarios use the same orchestrator and provider contract; differences remain in domain configuration/adapters. |
| P02-AC04 | Evaluation | Repeated live trials and deterministic failure tests are recorded separately; trace, state, latency and cost or local resource measures are captured. A phase-specific success target is agreed before the readiness run. |

These are phase-level criteria to refine and approve before implementation. Map each to reproducible tests/evidence in the detailed phase specification. Earlier established capabilities remain regression-protected.

## 5. Required validation focus

QA-01/02/03/04/05/06/07/08/09/10/11/17; E02 (read-only), E11 and early E12. E06/E07 spikes are exploratory, not established. Run live-model tests, record versions and denominator; R4 review and approval.

Follow [QUALITY_STRATEGY.md](../../quality/QUALITY_STRATEGY.md) and the [validate-build skill](../../../.agents/skills/validate-build/SKILL.md). Use the [validation report template](../../quality/VALIDATION_REPORT_TEMPLATE.md). Listed QA categories are minimum planning focus, not an exemption from other applicable gates. Missing mandatory evidence is BLOCKED; a known blocker is FAIL. Applicable R3/R4 work requires independent review and human approval.

## 6. Explicitly deferred / outside this phase

Unrestricted tools, autonomous writes, arbitrary SQL, final provider choice, hybrid/fully offline inference architecture, complete voice interface.

## 7. Demonstration and decision checkpoint

Show real read-only requests with verified data in both modes; record latency, costs/local resource use and routing evidence. If mandatory live-mode evidence is unavailable, phase readiness is BLOCKED unless founder approves a revised milestone sequence; dual-mode release support is still required.

Before advancing: record approved criteria, actual results, residual risks, decisions and approval in the [build status ledger](../../../harness/BUILD_STATUS.md). A phase pass does not itself authorize merge, push or deployment. If findings change the approach, revise the relevant specification/ADR and revalidate affected established contracts.

## 8. Before implementation

Complete a detailed specification using the [phase specification template](../PHASE_SPEC_TEMPLATE.md). Confirm actual risk, dependencies, budgets, exact acceptance tests and ownership. Do not invent commands or evidence. This brief is not a command to start coding.
