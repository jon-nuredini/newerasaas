# P02-S03 Cloud Intelligence validation report

## 1. Decision

- **Verdict:** BLOCKED for S03 acceptance; initial implementation is ready for targeted independent review and founder live-use decision.
- **Validation level:** Change / S03 in progress.
- **Branch:** `codex/p02-intelligence`.
- **Published activation-preparation source revision:** `fd1ef136a947a51e63f6b0ffb60826f482ec4449`.
- **Local native conversation remediation source revision:** `adb09c7270a97dfff639b43bd12e2ad0f118ed9b`.
- **Previous published candidate baseline:** `6b87b782538dee23efb0f7d3c4ce7fa9a1acc81c`.
- **Prior source implementation:** `9e31de024b7b7a01a9c42c1ce3dadc9637a6336e`.
- **Exact-revision CI:** the latest remote run `51173600477` targeted prior remote source `909e531565989741c508b12803f78d028bbcd455`; all three jobs failed before executing any step. Earlier run `51161422544` was likewise blocked. The account payment/spending-limit restriction remains unresolved, and no hosted workflow has run against local remediation `adb09c7270a97dfff639b43bd12e2ad0f118ed9b`. This is an external validation blocker, not a code test result.
- **Baseline:** S02 accepted candidate `566dc63a1d36f39db7f66e79d7801ec4178be4b1`.
- **Risk:** R4 - external provider boundary, model tool proposals, cloud data routing, credential and native transport.
- **Summary:** The implementation-session native trace found two causes: the S04 PostgreSQL service was stopped while HTTPS-only health reported connected, and the simulator's deliberately delayed response exceeded the existing six-second model deadline after partial output. Health now checks PostgreSQL, and delayed simulation polls cancellation four times per chunk so the complete stream remains within the existing deadline. Regression coverage requires three ordered text chunks and one completed outcome. No live provider call or model trial was run. Credential and billable-use authorization, exact-revision hosted CI and separate GOV-001 review remain outstanding.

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
| Backend regression and activation tests | `services/backend/tools/run_local_validation.py`: 156 passed against restricted PostgreSQL 17.12, including DPAPI, budget, supervisor, database-dependent health, delayed-stream completion and deterministic-route tests | PASS for the local working tree; no live provider call |
| Frontend test/build | `npm test -- --run`: 17 passed; `npm run build`: passed | PASS |
| Native Rust format/test | `cargo +1.93.1 fmt -- --check`; `cargo +1.93.1 test --locked`: 18 passed, one existing opt-in native transport test ignored | PASS for compiled tests; ignored test is not claimed |
| Production separation | Existing production artifact test excludes `intelligence/openai_responses.py` and S04 development modules, including credential and simulator modules | PASS in local backend suite |
| DPAPI credential storage | Synthetic round-trip, ciphertext-only persistence, ACL checks, replacement/removal and corrupt-state fail-closed tests | PASS on this Windows user session; no real key provisioned |
| Local pre-dispatch budget | Persisted reservation, request/input/output ceilings, per-request output cap and no transport call after exhaustion tests; reported usage stored separately | PASS for tested deterministic cases; not a billing guarantee |
| Native readiness reflects database dependency | `/health` executes `SELECT 1` through the application engine. Database failure returns generic 503 plus correlation ID and emits only sanitized diagnostic metadata. Focused regression covers healthy and unavailable cases | PASS against actual PostgreSQL for healthy path and injected SQLAlchemy failure for unavailable path |
| Visible native deterministic conversation | With local source `adb09c7270a97dfff639b43bd12e2ad0f118ed9b`, health returned unavailable while the existing S04 container was stopped and returned connected after starting the same container and volume. Three ordinary native turns succeeded before the simulator timing correction. On the final simulator code, one delayed native turn showed a partial text fragment, then completed with the full assistant message retained. A stop action was exercised, but a final-code attempt raced with completion; automated backend cancellation tests remain the definitive cancellation evidence | PASS for three ordinary turns and one final-code delayed turn; 1/1 delayed stream visibly incremented and completed; no live AI evidence |
| Exact-revision hosted CI | Run `51161422544`; GitHub did not start `desktop-linux`, `checks` or `postgres-security` because of an account payment/spending-limit restriction | BLOCKED before workflow steps |
| Live Cloud quality and cost | No credential or paid request authorized; no real model response or English/Albanian trial executed | NOT_RUN, founder decision required |
| Actual live Cloud conversation | No API key or paid request authorized | NOT_RUN |
| Separate security review | Required under GOV-001 for R4 implementation and evidence | BLOCKED pending separate non-participating review |

## 4. Current model and live-use decision

Recommended initial validation candidate: `gpt-5.4-mini-2026-03-17`. Official model documentation currently lists Responses API, streaming, function calling and structured outputs. Published standard short-context rates are USD $0.75 per 1M input tokens and $4.50 per 1M output tokens. There is no live evidence yet for this product's tool selection, Albanian performance, latency or groundedness.

Bounded validation envelope, still subject to explicit founder authorization for credential provisioning and billable execution:

- 20 synthetic scenario trials, up to two provider requests per trial, maximum 40 requests.
- The 1,200-token output cap and 40-request cap imply a maximum of 48,000 output tokens, not 60,000. At $0.75 per 1M input and $4.50 per 1M output tokens, the arithmetic estimate is $0.441 for 300,000 input and 48,000 output tokens.
- The local implementation reserves each serialized request's UTF-8 byte count as a conservative input-token proxy and up to 1,200 output tokens before dispatch. Persisted limits are 40 requests, 300,000 input-byte proxy units, 48,000 output tokens and $1 estimated cost. Failed or uncertain dispatches consume reservations. Provider usage is recorded separately and does not refund reservations. No automatic retries.
- These are application stop conditions, not a provider-side billing cap. Repeated context and tool schemas are counted in each request. Exact usage and charges can differ; recheck current pricing before any paid trial.

The hidden-input helper is `services/backend/tools/manage_s03_cloud_credential.py`. From repository root, run `services/backend/.venv/Scripts/python.exe services/backend/tools/manage_s03_cloud_credential.py set`, then use `status` to verify presence without showing the credential. Use `remove` to delete it. The credential is encrypted with Windows user-scoped DPAPI and protected by a private ACL. The supervisor strips `OPENAI_API_KEY` from child environments; the backend reads the encrypted store. No key was created, stored or passed to the application in this work.

The founder has not authorized live credentials or paid requests. Do not paste an API credential into chat. The explicit deterministic simulator uses `S03_DETERMINISTIC_PROVIDER=1` and performs no network or business operations; it is not live AI evidence.

## 5. Changes and limitations

Changed implementation files are listed in the source handoff and exact commit. The P02 specification and ADR-010 were reconciled with the founder's new OpenAI reference-provider authorization. ADR-011 records the adapter and its trust boundaries.

No business mutation, Local runtime, persistent conversation history, production conversation API, production authentication, provider retry, or automatic Cloud/Local fallback was added. Provider usage is recorded as reported metadata. Remote inference may continue and incur charges after local cancellation or transport closure. DPAPI storage protects against ordinary other-user file access, not same-user processes, administrators or a compromised OS; it is not production secret management. No production privacy or regulatory claim is made.

The native shell and Vite HMR remain running. With PostgreSQL stopped, the original build incorrectly showed connected; a conversation failed before orchestration generated text. The corrected health endpoint showed unavailable while stopped and connected after the existing S04 container was restarted. Three ordinary deterministic turns completed in the initial native reproduction. A delayed stream then emitted one text fragment and ended with a safe correlated failure. Source inspection established that its 20 × 180 ms polling loop was repeated for each of three chunks, exceeding the unchanged six-second model deadline. The loop is now four intervals per chunk. Against the final source, the native UI showed the delayed assistant response incrementally and retained the completed message. The native Stop action was used, but the latest manual attempt raced with completion; the automated S02 cancellation suite passed. The full backend suite passed 156 tests. No live provider was contacted. The isolated S04 PostgreSQL container is started on loopback port 5434 and its persistent volume is preserved.

## 6. Next gates

1. Run full relevant backend and production-artifact regressions and exact-revision CI after the implementation is finalized.
2. Prepare the targeted independent review package for source, provider event translation, credential boundary, tool authorization, cancellation, data routing, production exclusion and test evidence.
3. Obtain separate GOV-001 review and founder approval of the proposed model, key setup and maximum spend before live synthetic trials.
4. Record live trial denominator, outcomes, prompt/tool contract versions, model, latency, reported token usage, estimated cost and database state only after authorized execution.

S03 is not accepted. P02 remains open.
