# P02-S03 Cloud Intelligence validation report

## 1. Decision

- **Verdict:** BLOCKED for S03 acceptance; initial implementation is ready for targeted independent review and founder live-use decision.
- **Validation level:** Change / S03 in progress.
- **Branch:** `codex/p02-intelligence`.
- **Source candidate:** `9e31de024b7b7a01a9c42c1ce3dadc9637a6336e`.
- **Exact-revision CI:** run `51161422544` did not start any job because GitHub reported an account payment/spending-limit restriction. This is an external validation blocker, not a code test result.
- **Baseline:** S02 accepted candidate `566dc63a1d36f39db7f66e79d7801ec4178be4b1`.
- **Risk:** R4 - external provider boundary, model tool proposals, cloud data routing, credential and native transport.
- **Summary:** The backend Cloud adapter, development-only route and typed native streaming commands compile and pass deterministic transport, restricted-PostgreSQL route and UI tests. No live provider call or model trial was run. A credential and billable-use decision and separate GOV-001 review remain outstanding.

## 2. Scope and architecture

OpenAI is the initial reference Cloud adapter, not the exclusive platform provider. `intelligence/openai_responses.py` uses the existing pinned `httpx` dependency and fixed Responses API URL. The adapter translates SSE content, completed function-call proposals, token usage and safe provider errors into the accepted S01 contracts. Function arguments are not proposed until a complete provider event arrives. The orchestrator maps proposals to the trusted read-only rental and agency registry and reruns P01 authorization with restricted application credentials.

The development route exists only in `s04/dev_app.py`. It is disabled unless the explicit Cloud flag, model setting and backend credential are present. Cloud mode is off in the composer until the user explicitly selects it for that conversation, and organization changes reset it. S04 context establishes the actor and selected organization from verified session and authoritative membership state. Cloud routing is supplied by trusted backend composition as `CLOUD_ALLOWED`; no client field selects provider or routing. Local-only requests are rejected by the adapter without transmission. The `s04_dev_supervisor.py` removes provider credential and configuration variables from the Tauri/Vite child environment while the backend child can receive them only when all enablement values are present.

The debug-only Rust transport exposes fixed, typed conversation commands for organization UUID plus bounded user text. It retains the existing pinned HTTPS backend and native session handling, emits only normalized backend execution events, bounds response/event sizes and duration, tracks at most four active runs, and closes the response when cancelled. It accepts no arbitrary URL, HTTP headers, model ID, actor, role, entitlement, tool operation or credentials from React. Production Rust builds exclude this command module and the production source archive excludes the S04 development app and OpenAI adapter.

## 3. Acceptance evidence

| Requirement | Evidence | Status |
|---|---|---|
| Provider request, streaming and error translation | MockTransport checks for fixed Responses URL, `store: false`, incremental text, provider token usage, sanitized 401, unknown tool rejection, Local-only refusal and tool-call reference round-trip | PASS, mocked transport only |
| Complete tool arguments | Deterministic fragmented argument SSE test; no proposal until `response.function_call_arguments.done`; complete values are normalized and revalidated by S02 | PASS, mocked transport only |
| Server-authoritative execution and tenant | S04 route with deterministic test adapter and actual restricted application role; owner membership is resolved; read-only `rental.records.read` runs; returned response is grounded in the synthetic result; before/after database rows are unchanged | PASS for synthetic adapter path |
| Wrong organization and safe failure | Actual route returns not-found for an organization outside verified membership; no assistant response is returned | PASS |
| Desktop event rendering | Focused component test delivers a text delta and terminal event, confirms the response appears and the composer exits generation state; production-mode UI test confirms no request is invoked | PASS, frontend event simulation |
| Native Rust build/test | Rust 1.93.1 format check and `cargo test --locked`: 18 passed, 0 failed, 1 pre-existing opt-in native/PostgreSQL transport test ignored | PASS for compiled tests; ignored test is not claimed |
| Backend regression | `services/backend/tools/run_local_validation.py` using the existing backend virtual environment and restricted PostgreSQL 17.12: 142 passed | PASS against actual isolated PostgreSQL 17.12 |
| Frontend test/build | `npm test`: 17 passed; `npm run build`: passed | PASS |
| Production separation | Source allowlist excludes `intelligence/openai_responses.py` and `s04/dev_app.py`; fresh production artifacts checked for development route and native IPC markers | PASS |
| Exact-revision hosted CI | Run `51161422544`; GitHub did not start `desktop-linux`, `checks` or `postgres-security` because of an account payment/spending-limit restriction | BLOCKED before workflow steps |
| Live Cloud quality and cost | No credential or paid request authorized; no real model response or English/Albanian trial executed | NOT_RUN, founder decision required |
| Actual native Cloud conversation | Provider credential/live execution unavailable; native stream commands compile but were not exercised against a live provider | NOT_RUN |
| Separate security review | Required under GOV-001 for R4 implementation and evidence | BLOCKED pending separate non-participating review |

## 4. Current model and live-use decision

Recommended initial validation candidate: `gpt-5.4-mini-2026-03-17`. Official model documentation currently lists Responses API, streaming, function calling and structured outputs. Published standard short-context rates are USD $0.75 per 1M input tokens and $4.50 per 1M output tokens. There is no live evidence yet for this product's tool selection, Albanian performance, latency or groundedness.

Proposed bounded validation envelope, subject to founder approval:

- 20 synthetic scenario trials, up to two provider requests per trial, maximum 40 requests.
- Aggregate token ceiling: 300,000 input and 60,000 output tokens. At the listed rates, estimated maximum is $0.495: 300,000 x $0.75 / 1,000,000 plus 60,000 x $4.50 / 1,000,000. This is a planning estimate, not a provider quote or guarantee; provider charges and price changes must be checked before execution.
- Proposed account/project spend cap: USD $1 for this validation, with per-request output bound 1,200 tokens and total validation stopped at the first budget or request limit. No automatic retry.
- Key setup proposal: create a restricted development API key in the provider dashboard and store it in a Windows per-user DPAPI-protected secret under `%LOCALAPPDATA%\NewEraSaaS\S03`; a narrowly scoped supervisor should read it without command-line arguments and pass it only to the backend process. Do not store it in repository files, frontend environment variables, or persistent application preferences. The DPAPI credential helper and setup remain to be established before live execution.

The founder has not authorized live credentials or paid requests. Do not paste an API credential into chat. The S03 mocked path can continue without this decision.

## 5. Changes and limitations

Changed implementation files are listed in the source handoff and exact commit. The P02 specification and ADR-010 were reconciled with the founder's new OpenAI reference-provider authorization. ADR-011 records the adapter and its trust boundaries.

No business mutation, Local runtime, persistent conversation history, production conversation API, production authentication, provider retry, or automatic Cloud/Local fallback was added. Provider usage is explicitly logged as reported and unverified metadata. Remote inference may continue and incur charges after local cancellation or transport closure. The current secret source is process environment when externally configured; DPAPI setup is proposed but not implemented because no live credential is present or authorized. No production privacy or regulatory claim is made.

## 6. Next gates

1. Run full relevant backend and production-artifact regressions and exact-revision CI after the implementation is finalized.
2. Prepare the targeted independent review package for source, provider event translation, credential boundary, tool authorization, cancellation, data routing, production exclusion and test evidence.
3. Obtain separate GOV-001 review and founder approval of the proposed model, key setup and maximum spend before live synthetic trials.
4. Record live trial denominator, outcomes, prompt/tool contract versions, model, latency, reported token usage, estimated cost and database state only after authorized execution.

S03 is not accepted. P02 remains open.
