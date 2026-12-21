# ADR-010 - P02 model-independent intelligence contracts

**Status:** Approved for P02-S01 scope by founder authorization, 2026-12-21
**Owner:** Founder
**Related:** ADR-005 modular monolith, ADR-006 desktop/backend boundary, ADR-007 model gateway, P02 detailed specification

## Context

P02 needs a provider-independent model request and event boundary that supports Cloud and Local inference without trusting model output or forcing capability equivalence. P01 provides server-authoritative actor, tenant, role, entitlement, database and native transport controls. P02-S01 is authorized for contracts and a deterministic test adapter, not live provider integration or the full conversation loop.

## Options and evidence

1. **Direct backend contracts and a small adapter protocol.** Reuse the existing backend's Python and Pydantic stack, keep dependencies pinned, and expose async typed contracts. This is the smallest approach consistent with the modular monolith.
2. **Third-party agent framework.** Could provide loop/tool abstractions, but introduces a larger runtime surface and provider-specific conventions before live-provider requirements are measured.
3. **Provider SDK contract as core.** Initially convenient, but couples orchestration and frontend-facing semantics to one vendor.

No live provider, model, runtime or throughput has been tested for P02-S01. Ollama and llama.cpp are Local evaluation candidates, and OpenAI is a Cloud reference candidate only; their capability and routing behavior will be measured in later slices.

## Decision

- Keep intelligence contracts in the backend modular monolith and use the existing Pydantic v2 validation dependency. Do not add an agent framework or provider SDK in S01.
- Define a versioned provider-neutral contract for model descriptors/capabilities, messages, requests/responses, structured and read-only tool proposals, stream events, cancellation, timeouts, correlation, safe errors and usage/resource metadata.
- Declare capabilities explicitly as supported, unsupported or unknown. A capability that is unknown or unsupported must not be used.
- Provider adapters may produce content and proposals; they may not execute business tools or assert identity, tenant, membership, role, entitlement or authorization.
- Make mode and routing policy explicit and backend-owned. Local-only requests fail closed if Local inference is unavailable and never silently fall back to Cloud.
- Put deterministic fake-adapter code under backend tests, not the production source allowlist.
- Keep the S01 implementation limited to contracts, protocol and focused deterministic tests. The bounded orchestrator and tool registry are S02.

## Consequences and validation

P02 contracts can be tested without paid calls or model weights, but this does not establish live intelligence quality or provider compatibility. Contract tests must verify version and unknown-field rejection, capability mismatch, typed proposal/event validation, safe provider failure, cancellation and timeout representations, correlation preservation and fake-adapter determinism. P02-AC01 and P02-AC04 remain live Cloud and Local phase-exit gates.

R4 review is required for changes that affect tool authority, credential/data routing or Local endpoint trust. The separate reviewer must inspect source and execution evidence and disclose provenance under GOV-001. Founder acceptance remains separate. Reconsider this ADR when actual provider capability, latency, cost, hardware or security evidence warrants change; preserve the no-silent-fallback rule.

## Revision history

- 2026-12-21: Founder authorized P02-S01 architecture and contract implementation. No Cloud or Local provider was selected for implementation, and no paid usage, credential provisioning, runtime install or model download was authorized.
