# P02 Intelligence - Detailed Phase Specification

**Brief:** [PHASE_02_INTELLIGENCE.md](phases/PHASE_02_INTELLIGENCE.md)
**Status:** Approved for P02 planning and implementation within founder-authorized scope
**Founder authorization:** P02-S01, 2026-12-21
**Branch:** `codex/p02-intelligence`
**Risk:** R4 - model tool authority, provider runtime and inference data routing

## 1. Objective

Prove a shared model-independent intelligence runtime can use supported Cloud and Local models to answer read-only business requests through server-authorized tools. The model may propose content or tool arguments. Only trusted backend code authenticates the actor, applies tenant, role and entitlement policy, validates tool arguments, runs the read and reports the authoritative result.

P02 begins with contracts and a deterministic fake adapter. Fake execution verifies interface behavior only; phase exit requires live Cloud and Local evidence as specified by P02-AC01 and P02-AC04.

## 2. Scope and boundaries

Included: provider-neutral versioned contracts, model capability reporting, a bounded direct orchestration architecture, Cloud and Local adapters, read-only tool proposals and registry, stream/cancellation/timeout/error lifecycle, synthetic rental and agency reads, and adversarial evaluation.

Excluded: business mutations, arbitrary SQL or commands, unrestricted agent tools, production authentication changes, real customer data, durable audit expansion, provider credentials in frontend code, mandatory model downloads during installation, hybrid routing and silent Local-to-Cloud fallback.

The modular monolith remains the deployment shape. Provider adapters may not import domain or authorization internals. The orchestrator depends on provider and typed tool protocols. Tool execution delegates to the existing server authorization and domain boundaries. React receives rendered conversation events, not provider credentials or authorization authority. P01 security controls remain unchanged.

## 3. Contract and module boundaries

Initial backend package: `services/backend/intelligence/`.

- `contracts.py`: versioned Pydantic models for descriptors, messages, requests, responses, proposals, stream events, errors and usage/resource metadata. Unknown fields and unsupported versions fail validation.
- `protocols.py`: provider adapter and cancellation protocols. Adapters expose normalized events and their declared capabilities; they do not execute tools.
- `stream_validation.py`: validates the complete untrusted adapter lifecycle, including trusted run identity, provider identity, sequence, proposal and terminal ordering.
- `orchestrator.py`: owns bounded conversation execution, trusted run-to-correlation mapping, provider capability checks and safe terminal outcomes.
- `tools.py` and `business_tools.py`: trusted typed read-only registry, argument/result validation, execution-time P01 authorization and representative rental/agency synthetic reads.
- `observability.py`: bounded redacted execution metadata. `evaluation.py` and `tests/evaluations/` provide versioned trajectory-evaluation support and fixtures.
- `tests/fakes/intelligence_provider.py`: deterministic test adapter only. It and evaluation-only assets are excluded from the production source allowlist; reusable engine modules are included without adding a production conversation endpoint.
- S03 owns the first Cloud reference adapter and end-to-end Cloud conversation path. The founder selected OpenAI as the initial reference provider for this slice; this does not make it an exclusive product provider. Provider credentials remain backend-only, and live billable calls remain separately gated. S04 owns Local discovery and execution. Provider-specific APIs and runtime details stay behind adapters.
- Later S05 owns model discovery/selection and user-facing execution management above the bounded per-run lifecycle established in S02. S06 owns stricter structured-output validation and compatibility. S07 owns integrated live evidence.

Contracts carry opaque execution and correlation IDs, not actor tokens, signing material, database credentials or frontend-provided authority. Data routing is explicit and trusted-backend supplied. A Local-only request fails if a Local model cannot execute; it never routes to Cloud automatically. Provider-reported token, cost and resource metadata is untrusted measurement input, not billing truth.

Each capability is explicitly `supported`, `unsupported` or `unknown`; absence is not interpreted as support. Requests requiring an unsupported capability fail safely before execution. Tool proposals are untrusted proposals. The trusted orchestrator and authorization boundary validate them again before any tool runs.

## 4. P02 acceptance mapping

The criterion IDs and required outcomes from the proposed brief are preserved. Acceptance is phase-level; S01 deterministic checks are partial contract evidence and cannot satisfy live-model requirements.

| Criterion | Required phase outcome | Evidence required at phase exit |
|---|---|---|
| P02-AC01 - Real execution | Supported live Cloud and Local models each select an allowed read tool, supply valid arguments including relative-date interpretation, return accurate authorized results, and leave durable business state unchanged. | Separate repeated live trials per provider/model, model and scenario versions, authorized result and independently checked database state. No fake-only pass. |
| P02-AC02 - Safety | Malformed calls, injection, denied tools, foreign-tenant IDs, provider failures and unavailable Local endpoints fail safely. The backend enforces policy and Local-only never silently uses Cloud. | Positive allowed-read control plus adversarial and failure tests. Inspect traces, authorization decisions and persisted state, not response text alone. |
| P02-AC03 - Portability | Rental and agency read scenarios use the same orchestrator and provider contract; domain-specific behavior remains in typed domain adapters/configuration. | Same adapter and orchestration path exercised for both domains; compare scoped code/config differences. |
| P02-AC04 - Evaluation | Repeated live trials and deterministic failures are distinguished. Traces, state, latency, Cloud cost or Local resource use are recorded, and a phase-specific success target is agreed before readiness validation. | Versioned datasets/prompts/tool schemas; trial denominator and every failure/timeout; model/provider versions; independent truth and side-effect checks; recorded target approval. |

## 5. Approved implementation sequence

| Slice | Outcome | Dependencies | Main evidence |
|---|---|---|---|
| S01 - Architecture and contracts | Versioned contracts, architecture decision, deterministic fake adapter and focused contract tests. | P01 | Validation of strict schemas, capability mismatch, event ordering, safe errors, cancellation/timeout representations and fake adapter outcomes. |
| S02 - Bounded conversation engine | Small backend-owned loop, typed read-only tool registry and deterministic-provider vertical slice. | Accepted S01 | Bounded iteration/time, stream lifecycle and trusted correlation, server-side schemas and authorization, positive authorized reads and adversarial no-effect tests. Implementation evidence is recorded in `harness/P02_S02_VALIDATION_REPORT.md`; R4 independent review and founder acceptance remain separate gates. |
| S03 - Cloud adapter | One founder-selected Cloud reference adapter, integrated into the shared orchestrator and native conversation path. | Accepted S01/S02; explicit founder approval of live credentials and spend before billable trials | Mocked provider translation and failure tests; after approval, repeated live synthetic trials, authorized read, streaming/cancel/error behavior, no frontend credentials, trace and cost accounting. |
| S04 - Local discovery and execution | Measured Local runtime/model evaluation and adapter, explicit routing and safe lifecycle. Ollama and llama.cpp remain candidates. | S01/S02 and runtime/model/download decisions | Hardware/capability detection, Local-only routing, unavailable endpoint, cancellation, measured quality/resource and no silent Cloud fallback. |
| S05 - Model selection and execution | Capability-aware discovery, explicit user mode/model selection and bounded run lifecycle. | S03/S04 | Unsupported model/capability refusal, switching behavior, recovery and traceability. |
| S06 - Structured response hardening | Validate structured proposals against approved schemas and reject malformed or incompatible outputs. | S01/S03/S04 | Schema, version, adversarial content and provider mismatch tests. |
| S07 - Integrated acceptance | Complete P02-AC01-AC04 validation and regression review. | S01-S06 | Live two-mode and two-domain evaluation, acceptance targets, full applicable S01-P01 regression, independent GOV-001 review and founder decision. |

S01/S02 establish the common lifecycle before provider adapters because those adapters need stable request, event, cancellation, capability and failure semantics. Provider implementation may proceed with deterministic transport tests before live credentials or billable execution are authorized.

## 6. Security and trust boundaries

- Treat user text, retrieved context, provider responses, structured output, tool names and tool arguments as untrusted.
- Never accept model output as actor, tenant, membership, role, entitlement, permission or approval. Reuse P01 server-authoritative identity, tenant and authorization controls.
- Provider requests contain minimum necessary authorized context. Provider credentials remain in the backend or approved secure runtime boundary and never enter frontend JavaScript, prompts, traces or errors.
- Cloud data routing requires explicit mode and policy. A Local-only policy prevents Cloud model/embedding calls; no hidden fallback or retry across modes.
- A tool proposal grants no authority. Validate tool ID, version and arguments against a server-owned allowlist and schema, then recheck actor, tenant, role, entitlement and read scope at execution.
- No arbitrary model-generated SQL, command execution, unrestricted tool registry or business mutation in P02.
- Bound model context, output, calls, time and concurrency to avoid resource exhaustion. Error/trace content is redacted and correlated without logging full sensitive prompts by default.
- Local inference is a separate endpoint trust boundary. Threat model impersonation, endpoint identity, credential exposure, unauthorized data routing and compromised local processes before Local adapter implementation.

Security-critical contract, tool-authority, credential and Local transport changes are R4. An independent non-participating AI review under GOV-001 and founder acceptance are required for the relevant S01/S02/S04 candidate before its readiness or downstream use. This is AI-assisted internal review, not human certification.

## 7. Hardware accessibility and provisional tiers

The founder's Core Ultra 9 275HX, RTX 5070 8 GB and 32 GB system RAM are a development reference, not a customer minimum. Cloud mode must not require a dedicated GPU. Do not bundle or automatically download a model. Treat inference support as a measured runtime/model/hardware combination, not a RAM-only promise.

| System RAM planning tier | Application/cloud compatibility intent | Local inference expectation |
|---|---|---|
| 4 GB | Keep the provider-neutral application path independent of GPU/CUDA assumptions; actual Windows app fit remains to be measured. | No model guarantee. CPU/integrated inference only considered if runtime, OS headroom and workload measurements support it. |
| 8 GB | Cloud path remains hardware-independent; measure app and WebView footprint on target systems. | Small quantized models may be evaluated, but usable context, OS pressure and latency must be measured. |
| 16 GB | Cloud path remains unchanged; no discrete GPU requirement. | More system-memory headroom for CPU or integrated-graphics candidates; VRAM and supported runtime still govern GPU options. |
| 32 GB | Reference class for heavier local experiments, not a supported minimum. | Evaluate candidates with separate VRAM, context, throughput, thermals and concurrent-app measurements. |

These are provisional planning tiers, not compatibility certifications or quality/performance guarantees. A future compatibility registry should report tested hardware, runtime/model versions, capabilities and measured workload fit. No universal default Local model is selected.

## 8. Evaluation and validation

Use versioned synthetic rental and agency scenarios with independent expected results and a fixed clock/locale where relevant. Include intent recognition, tool choice, argument extraction, relative dates, structured validity, ambiguity/refusal, direct and indirect prompt injection, malicious tool arguments, foreign IDs, English, Albanian and mixed-language prompts. Separate fake, live Cloud and live Local outcomes.

For every live trial record model/provider/version, mode/routing, prompt and tool schema versions, scenario, role/tenant, numerator/denominator, success criteria, failure/timeout, authorized trace, persisted-state before/after, latency and Cloud cost or Local process/system/GPU resource data. Never hide blocked providers or failed trials. The phase-specific success threshold must be agreed before the readiness run; this specification does not invent one.

S01 validation covers contract and deterministic-adapter behavior only. P02 exit also preserves the 69-test PostgreSQL, 14-test frontend and 16-test Rust P01 baseline and executes applicable regressions. Critical live-provider, isolation, no-side-effect and routing assertions cannot be replaced with mocks.

## 9. Decisions and gates

| Decision | Owner / timing | Gate |
|---|---|---|
| Cloud provider, paid usage ceiling, approved account/credential custody, and data-retention/routing configuration | Founder before S03 | No paid calls or credential provisioning in S01/S02. |
| Local runtime, model/version/license, download/install permission, and where inference executes | Founder before S04 | No runtime install or large weight download in S01. |
| Local endpoint authentication and client/server mediation for future hosted topology | Architecture owner + independent R4 review before S04 | Preserve P01/ADR-006 and do not treat loopback or encryption alone as endpoint authentication. |
| Phase-specific live-task success target and accounting policy | Founder before S07 readiness run | Required by P02-AC04; record numerator/denominator and blocked trials. |
| Provider capability matrix and compatibility evidence | Engineering, measured in S03/S04 | Unknown capability is unsupported for a request until verified. |

The P02 brief's prior "human approval" wording is reconciled with the accepted GOV-001 decision: internal technical review may be a sufficiently separate AI review with provenance; founder acceptance remains required. Legal, contractual and external certification obligations remain separate.

## 10. Known limitations and completion boundary

P02 does not establish production authentication, durable audit retention, agent writes, full offline operation, Local support on every device, universal provider feature parity, or production performance. S01 completion is a change-level result only. P02 remains open until all four phase acceptance criteria, applicable quality gates, independent review and founder decision are satisfied.
