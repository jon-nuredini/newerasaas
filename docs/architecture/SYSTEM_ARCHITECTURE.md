# Proposed system architecture | CL-ARCH-001

**Status:** Candidate architecture; not an approved stack or production design. Resolve immediate choices in P00 with small experiments, then refine contracts through implementation.

## 1. Logical topology
```text
Windows desktop shell (native permissions, install/update, secure credential adapter)
  Shared UI renderer / conversational workspace / generated pages
      | authenticated typed API + streaming events
      v
  Application services / policy + entitlement boundary
      |                           |
  Agent orchestration         Business capability registry
      |                           |
  Model gateway               Domain services / transaction rules
      |                           |
  Cloud provider OR local inference transport   Data / events / audit
      |
  Local AI runs on approved customer endpoint, not assumed reachable from cloud

Business DNA + memory, metrics, proactive jobs and workflow adaptation build on
versioned domain, capability, event and permission contracts.
```
The diagram is logical, not a network routing design. Proposed deployment is a hosted business API and DB with desktop UI and a secure local inference path; a backend in the cloud cannot directly call a customer's localhost. Validate client-mediated model exchange or authenticated local companion with a clearly defined trust boundary; never expose local runtimes publicly or accept arbitrary tool results as authoritative. Keep tool execution and authorization on trusted application services. No customer-specific core forks. Do not create eight microservices.

## 2. Modules and ownership
| Logical module | Owns | Does not own |
|---|---|---|
| Desktop adapter | Window, safe OS commands, secure storage, update lifecycle | Business permissions, domain state |
| Workspace/UI | Conversation state, trusted renderer, layout/navigation configurations | Arbitrary JS/HTML execution, direct writes to DB |
| Identity/policy | Trusted actor/tenant context, role/policy decisions, approval checks | Model reasoning |
| Entitlements | Subscription access state and feature/capability decision; test provider first | Payment processor selection, general model authority |
| Agent runtime | Intent, context assembly, plan, typed tool requests, bounded loop, streamed response | Authentication, permission grants, final monetary math |
| Model gateway | Provider adapters, capabilities, routing consent, cancellation, metering | Domain writes, policy overrides |
| Business DNA | Domain metadata, tenant config, relationships, approved rules | Arbitrary executable schema mutations |
| Domain operations | Validated queries and transactions, invariants, idempotency | UI layout, model prompts |
| Analytics | Metric definitions, deterministic queries, evidence and provenance | Unsupported causal claims |
| Proactive jobs | Scheduled/event-driven checks, freshness, alert lifecycle | Unauthorized automatic actions |
| Memory/adaptation | Provenance, scoped retrieval, observations and workflow proposals | Unreviewed policy promotion or code deployment |
| Data/observability | Persistence, migrations, jobs, redacted audit and traces | Cross-tenant access by default |

## 3. Candidate technology direction (not locked)
| Area | Proposed default | Required validation |
|---|---|---|
| Desktop | Tauri 2 + Rust native boundary | Windows installer/dev startup, streaming, restricted IPC, local inference path and failure behavior; compare Electron if materially better |
| UI | React, TypeScript, Vite; accessible component registry | Typed schema rendering and testability; future portability |
| Backend | Python/FastAPI modular monolith | Transaction and authorization ergonomics; compare other familiar stacks if evidence warrants |
| Data | PostgreSQL; SQLAlchemy/Alembic if Python chosen | Real app-role isolation, migrations, constraints; pgvector only when justified |
| AI | Custom bounded tool orchestration, provider adapters; llama.cpp/Ollama as local candidates | Structured outputs, live local/cloud success, Albanian/English, hardware/cost, privacy routing |
| Events | SSE or equivalent typed streaming; durable DB-backed jobs initially | Cancellation, retry, ordering, reconnection and audit |
| Tests | Pytest/Vitest/Playwright or appropriate desktop-native harness, real DB tests | Browser-only checks cannot certify packaged desktop behavior |
| Delivery | Git, CI, signed Windows installer and updates before release | Reproducibility, secrets, signing workflow and recovery |

No versions, libraries, endpoint names or provider capabilities are guaranteed. Verify official docs and installed environment during approved work, record decisions and pin supported versions. Current development hardware is Windows, RTX 5070 8 GB VRAM and 32 GB system RAM; measure real model resource constraints; do not infer all customers have this hardware.

## 4. Security/data trust boundaries
Separate authentication, tenant membership, role permissions, subscription access and per-action approvals. Server-side tools recheck all relevant conditions; client-supplied identity/tenant/approval is not trusted. Use isolated company records, tenant-scoped search/memory/cache/files/events/analytics, actual app DB roles, and transactional invariants. UI and local models are untrusted. Provider prompts should contain minimum authorized context; prevent injection from retrieved content and untrusted tool output. Secrets stored appropriately, no sensitive logs. Define retention, export and deletion before real customer data. Treat desktop IPC, local endpoints, updater and entitlement validation as separate attack surfaces.

## 5. Local and cloud inference
A provider request has explicit mode, allowed endpoint/model and data policy. Local mode means no unauthorized cloud inference/embedding; business API calls may remain remote in the proposed hosted topology. For client-mediated inference, trusted server issues constrained tool contracts, receives proposed arguments and validates all actions; do not accept client-asserted authoritative state or metrics. Threat-model loopback/LAN endpoint, authentication, malicious local services, unavailable model and cancellation. Store company memory/metric evidence independent of model. If no eligible provider exists, fail safely and explain; mode switch must be authorized. Hybrid routing and full offline are not initial requirements.

## 6. Early data design
Use relational constraints for shared identity, memberships, data ownership, critical transactions and versioned configs. Domain extensions can use typed relational models or validated metadata where appropriate; avoid universal EAV/JSON-only storage for critical invariants. Use a minimal capability/metadata contract early; evolve into full Business DNA in P04. Build event/provenance foundations before full memory and proactive phases. Record schema versions and compatibility. This is a design direction, not a finished entity diagram.

## 7. Scope and open decisions
See [decision register](../decisions/DECISION_REGISTER.md) and [core contracts](CORE_CONTRACTS.md). Decide enough for P01, then provider/agent details before P02. Entitlement boundary and test provider early; no real payment integration until separately approved. Pilot deployment, cloud provider, model packaging, sync/on-prem, final metrics and pricing are unresolved. Prefer a single coherent working slice over complete speculative implementation of every module.
