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

- 2026-12-21: Founder authorized P02-S01 architecture and contract implementation. No Cloud or Local provider was selected for implementation at that time; no paid usage, credential provisioning, runtime install or model download was authorized.

## P02-S02 refinement - bounded execution and tool authority

The founder authorized S02 after recording S01 acceptance. Keep the modular monolith and the provider adapter contract above. Add a small backend-owned orchestration layer rather than a third-party agent framework. The orchestrator owns run IDs, correlation, limits and terminal outcomes; the adapter owns only provider communication and untrusted normalized events.

Validate every adapter event against the versioned contract and lifecycle: initial run start, exact run/provider/model identity, contiguous sequence, unambiguous proposal, valid terminal reason and no event after terminal. A proposal is only a candidate. The orchestrator buffers it and waits for the provider stream to terminate normally before resolving the server-owned tool registry. It then validates the versioned schema and rechecks P01 identity, membership, role and entitlement at tool execution. Only typed read-only tools may be registered. Verified results are size-limited before being returned to the model.

Correlation is created by trusted backend context and held in a bounded, thread-safe run-to-correlation registry that is removed on every completion or failure path. Provider event IDs cannot replace it. Execution limits are trusted configuration and cannot be changed by model output. Diagnostics include bounded metadata only and reuse P01 redaction.

The production source archive includes the reusable contracts, adapter protocol, stream validator, orchestrator and typed tools. It excludes test adapters, synthetic evaluation datasets and evaluation helpers. This packaging does not add a production conversation endpoint or production authentication path. Tool authority, provider output validation and data routing remain R4 and require separate GOV-001 review of the applicable implementation evidence.

## P02-S03 refinement

The founder authorized OpenAI as the initial Cloud reference adapter, without authorizing paid requests or credential provisioning. The adapter uses the provider's fixed Responses API endpoint behind the accepted `ProviderAdapter` contract and the existing pinned `httpx` transport. It translates provider events into internal events, maps provider tool aliases back to the trusted registry, and never executes a proposal. The S04 development HTTPS composition enables this route only when an explicit development flag, model setting and backend-only credential are present. The Rust layer uses a fixed organization-scoped operation; frontend code cannot select a network destination, set authorization headers, or provide identity or role data.

Cloud requests use synthetic S04 data only and require the trusted execution context's `CLOUD_ALLOWED` policy. Local-only context is rejected before transmission. Live use requires a separate founder decision covering the exact model, current published pricing, token/request limits and a maximum spend. No live-model quality, Albanian-language reliability or production privacy claim follows from deterministic mocked transport tests. See ADR-011 for the S03 adapter decision and current candidate evidence.
