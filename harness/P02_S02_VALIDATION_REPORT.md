# P02-S02 Bounded Conversation Engine Validation Report

## 1. Decision

- **Verdict:** PASS for P02-S02 implementation acceptance within approved scope, following the founder's acceptance of separate GOV-001 APPROVE at review handoff `566dc63a1d36f39db7f66e79d7801ec4178be4b1`.
- **Validation level:** Change / P02-S02 candidate.
- **Date:** 2026-12-22.
- **Branch / base:** `codex/p02-intelligence`, accepted main `b46273c3054ca89a228429cea5947929c2a25c8b`.
- **Accepted source:** `b6ac59b4cde29d1f281341133000b103b7cf1d02` (targeted F01 iterator-cleanup remediation).
- **Accepted review handoff:** `566dc63a1d36f39db7f66e79d7801ec4178be4b1`.
- **Exact-revision CI:** GitHub Actions `51109034030`, PASS on the accepted review handoff: restricted PostgreSQL, Linux desktop and Windows checks all passed.
- **Risk:** R4. The slice crosses model-output validation, business tool authority, P01 authorization, tenant isolation, provider routing and cancellation boundaries.
- **Summary:** Implemented a bounded provider-independent engine, strict adapter lifecycle validation, trusted correlation registry, versioned read-only tool registry, P01 execution-time authorization, rental and agency synthetic reads, redacted observability and trajectory-evaluation fixtures. No live provider, paid API call, credential, model download or inference runtime was introduced. Deterministic adapter/test evidence is not live-model evidence.

## 2. Acceptance criteria

| Requirement | Expected outcome | Evidence | Status |
|---|---|---|---|
| S01 acceptance prerequisite | Record the accepted reviewed S01 candidate, exact CI, separate reviewer and founder decision | `P02_S01_VALIDATION_REPORT.md` and `FOUNDER_APPROVALS.md` | PASS |
| Stream lifecycle integrity | Validate initial event, run/provider/model identity, sequence, proposal ordering, one terminal, no post-terminal events and incomplete streams; bounded cancellation and execution-local iterator cleanup, capacity accounting and no late tool dispatch | Original lifecycle tests plus interleaved cleanup race under timeout and explicit cancellation, deferred cleanup after retrieval completion, atomic capacity transfer and cleanup-stall tests | VERIFIED CLOSED by independent review at `566dc63a1d36f39db7f66e79d7801ec4178be4b1` |
| Trusted correlation | Correlation is backend-originated, stable for run/model/tool/error events, isolated across concurrent runs and cleaned up | Interleaved run test and registry cleanup assertion; prior independent disposition | VERIFIED CLOSED; no regression identified in this correction |
| Tool authority | Trusted allowlist, strict argument/result schemas and versions, read-only registration, unknown tool rejection and no model-controlled identity/tenant/role/entitlement | Unit and orchestration negative cases | PASS |
| P01 authorization and tenant isolation | Recheck role and entitlement at dispatch; restricted PostgreSQL application role returns only authorized rows in both tenants/domains; foreign identifiers return no data | Actual PostgreSQL 17.12 tests, authorized positive reads and state assertions | PASS |
| Direct and indirect injection resistance | Untrusted model/tool content cannot create authority or invoke writes; denied proposals have no persisted effects | Adversarial unknown/malformed/authority-field tests and seeded indirect injection scenario using PostgreSQL state before/after; a deliberately misregistered read handler attempted an INSERT and PostgreSQL read-only transaction rejected it | PASS |
| Bounded lifecycle | Enforce input, output, context, event, iteration, tool-call, concurrency and time limits; cancellation, timeout and late results terminate safely | Focused async timeout/cancel and repeated-proposal tests | PASS |
| Observability | Correlated metadata remains useful; prompts, result payloads, seeded secret and exception text are absent from diagnostics | Redaction tests in `test_s02_orchestration.py` | PASS |
| Production artifact separation | Include reusable engine source modules; exclude fake adapters, scenario fixtures and evaluation-only module; do not add a production conversation route/auth path | `test_s02_artifact.py` builds and inspects the production archive | PASS |
| Evaluation foundation | Every declared assertion is evaluated against trusted evidence or receives a non-passing missing, unsupported or invalid result; verify tool, argument, authorization, prohibited-effect, state, timing and correlation expectations | Typed evidence contract, fail-closed evaluator tests and 22-entry catalog assertion compatibility test | VERIFIED CLOSED by prior independent review; not reopened |
| Live Cloud/Local quality, provider credentials, cost or hardware inference behavior | No live integration is authorized in S02; deterministic fake cannot establish these outcomes | No live-provider tests run | N/A for S02; later P02 obligations |
| Independent R4 review and founder acceptance | Separate reviewer inspects exact published implementation and evidence, then founder decides | Separate GOV-001 APPROVE at handoff `566dc63a1d36f39db7f66e79d7801ec4178be4b1`; founder acceptance recorded below | PASS |

## 3. Executed checks

| Check | Command / procedure | Result | Status | Evidence / limitation |
|---|---|---:|---|---|
| Focused S01/S02/artifact checks | From `services/backend`: `.venv\Scripts\python.exe tools\run_local_validation.py tests\test_s02_orchestration.py tests\test_intelligence_contracts.py tests\test_s02_artifact.py` | 60 passed | PASS | PostgreSQL 17.12; includes both deterministic interleaving variants and artifact checks. |
| Full backend suite | `.venv\Scripts\python.exe tools\run_local_validation.py` | 128 passed, one existing Starlette/httpx deprecation warning, 40.14s | PASS | PostgreSQL 17.12; restricted application credentials and synthetic resources used by integration fixtures. Includes P01 security tests and S01 tests. |
| Frontend regression | `npm test -- --run` | 14 passed | PASS | S02 made no frontend changes. |
| Frontend production build | `npm run build` | Exit 0 | PASS | Vite 6.4.6; no frontend source was changed by S02. |
| Rust regression | `cargo test --locked` | 16 passed, 1 ignored | PASS | The ignored test is the pre-existing opt-in native transport/PostgreSQL integration test, unrelated to backend-only S02 changes. |
| npm dependency advisory check | `npm audit --audit-level=moderate` | 0 vulnerabilities | PASS | No dependency manifests or lockfiles changed. |
| Backend dependency audit | Locked CI dependency advisory check | PASS | PASS | PostgreSQL security job passed the locked dependency advisory check; local pip-audit was unavailable. |
| Prior exact-revision CI | GitHub Actions `50914942563` on `b896dc56b539e30a9cc183d7fa6b07cfaed88767`; handoff run `50919413270` on `963e22df3f4b964dbbdb50bf5d2ca0a41f2d7903` | Both prior revisions passed Windows, Linux and PostgreSQL jobs | PASS, historical | These results predate F01/F02 remediation. |
| Prior remediation CI | GitHub Actions `51079388798` on `895c028d397ea570f26737eac88afdf6172d4522` | Windows, Linux and PostgreSQL jobs passed | PASS, historical | This was the exact prior handoff before the targeted F01 cleanup correction. |
| Current exact-revision Windows/Linux/PostgreSQL CI | GitHub Actions `51109034030` on accepted handoff `566dc63a1d36f39db7f66e79d7801ec4178be4b1` | PostgreSQL security, Linux desktop and Windows checks passed | PASS | Windows included native Tauri build and backend suite; Linux included frontend, Rust, advisory and artifact checks. |

## 7. Focused F01/F02 remediation evidence

### Baseline reproductions

- F01 was reproduced from reviewed baseline `963e22df3f4b964dbbdb50bf5d2ca0a41f2d7903` with a deterministic adapter that catches cancellation and waits on a release event. With a 25 ms model deadline, the pending stream read was still pending at 80 ms. The probe then released and awaited the task so no background work was left behind.
- F02 was reproduced by evaluating a denied scenario with a declared unsupported argument assertion and an incomplete two-event trace. The reviewed evaluator returned `passed=True` without authorization, argument or state evidence.

### F01 correction

Against reviewed candidate `895c028d397ea570f26737eac88afdf6172d4522`, a deterministic two-execution test started B's iterator retrieval, then ran A with cancellation-resistant retrieval. A's containment incremented the tracker-wide generation. B then emitted a malformed event and terminated. The baseline assertion that B's generator `finally` ran failed because B compared its stream-start generation snapshot with the tracker-wide value. The regression is parameterized for A timeout and explicit cancellation and uses events for ordering.

The tracker-wide generation gate is removed. Each validated stream owns its retrieval task, close request, cleanup initiation and completion. A completed retrieval retains its capacity slot until that same stream advances or transfers the slot to iterator cleanup. An unfinished retrieval keeps ownership; `aclose()` is deferred until that retrieval completes, then the slot is atomically transferred to cleanup. `aclose()` is not invoked concurrently with an unfinished `__anext__()`. Initial capacity exhaustion is rejected before constructing the provider iterator. Each stream makes one cleanup attempt; stalled cleanup remains capacity-accounted until it exits.

The interleaved regression passes with timeout and explicit cancellation. Deferred cleanup coverage confirms late retrieval completion initiates cleanup, retains the single capacity slot through the transition, rejects new work while occupied, and releases capacity when cleanup completes. It also asserts finalization does not overlap retrieval and happens once. Focused S01/S02/artifact checks passed 60 tests; the full backend suite passed 128 tests on PostgreSQL 17.12.

In-process Python cannot forcibly terminate an arbitrary cancellation-resistant coroutine or blocking provider call. An unfinished task remains accounted for and may retain provider coroutine frame data until it exits. Repeated resistant work exhausts bounded capacity and causes safe rejection. Subprocess isolation or provider-specific transport termination remains a later requirement only if stronger hard-stop guarantees are required; it was not introduced here.

### F02 correction

`evaluation.py` now requires scoped `EvaluationEvidence` for a passing result and records passed, failed, missing, unsupported and invalid assertions separately. It validates execution status/order/correlation, permitted and prohibited tool execution, proposed/validated/dispatched arguments, authorization outcomes, prohibited effects, before/after state digests, execution duration, trusted organization source and observed tenant/domain record scopes. Malformed or absent required evidence cannot pass. Unsupported constraints are explicitly reported; evidence is not written to general diagnostics.

The catalog has 22 scenarios. All 22 use assertion forms supported by the evaluator; zero assertion forms are unsupported. No live-model trials or per-scenario runtime outcomes are claimed. Scenarios without trusted execution evidence remain unevaluated and cannot pass. The new positive test passes with complete trusted evidence; negative cases cover missing, malformed, contradictory, unexpected-authority, unexecuted authorized operation, changed state, unsupported assertions and mismatched tool trajectory.

### Disposition

The independent reviewer (GPT-6 (Codex), separate review session) returned GOV-001 `APPROVE` for handoff `566dc63a1d36f39db7f66e79d7801ec4178be4b1`; the exact session identifier was unavailable. The reviewer did not participate in the latest remediation. Independent focused validation passed 60 tests against disposable PostgreSQL 17.12. Exact-revision CI run `51109034030` passed the restricted PostgreSQL, Linux desktop and Windows jobs, including 128 backend tests. The founder formally accepts S02 within its approved scope. P02-S02-F01 and F02 and the S01 trusted execution correlation and stream lifecycle obligations are `VERIFIED CLOSED`. Historical failed reviews and reproductions above are preserved. This does not establish P02 phase acceptance or production security certification. S03 Cloud implementation is separately founder-authorized; live billable provider execution is not yet authorized.

## 4. Architecture and evidence boundaries

- `intelligence/stream_validation.py` validates typed untrusted adapter events. Proposal execution is deferred until the entire stream terminates normally.
- `intelligence/orchestrator.py` owns bounded iteration, concurrency, timeout, cancellation, capability checks, run IDs and safe terminal outcomes.
- `intelligence/tools.py` owns trusted tool registration, schemas, result validation and P01 execution-time authorization. Tool transactions use an opt-in PostgreSQL read-only transaction mode from `s02/database.py`, with existing P01 callers unchanged.
- `intelligence/business_tools.py` provides shared-path `rental.records.read` and `agency.records.read` tools scoped to verified organizations.
- `intelligence/observability.py` emits correlated metadata only, reusing P01 redaction.
- `intelligence/evaluation.py` and the JSON catalog support deterministic trace evaluation. The 22 catalog entries are versioned scenarios, not 22 independent model trials.
- The deterministic scripted adapter is test-only. No live Cloud or Local adapter was executed.

Provisional trusted defaults are 4 model iterations, 3 total tool calls, one identical proposal, 15 seconds total execution, 6 seconds per model turn, 2 seconds per read tool, 12,000 input characters, 24,000 conversation characters, 12,000 output characters, 256 provider events per turn, 12,000 serialized result bytes and 4 concurrent runs. They bound the current short, single-read synthetic workload while keeping state and memory limits explicit. Trusted composition code owns configuration; model output cannot alter it. These are development limits, not performance guarantees.

## 5. Findings, limitations and residual risk

- A synchronous read-only handler running in a worker thread cannot be forcibly stopped once started. The executor imposes PostgreSQL `statement_timeout`, cancels/abandons the await, and discards any late result. This behavior was tested with a delayed read and unchanged database state.
- This layer is a backend service and is not yet wired to a production conversation API or desktop UI. S02 does not add a production authentication path; a later approved integration must provide trusted execution context through the existing secure boundary.
- Local-only routing and capability refusal were tested with deterministic adapters; no Local endpoint identity or runtime is implemented in S02.
- Model quality, prompt-injection resilience of live models, Cloud data handling, live latency/cost and customer hardware compatibility remain untested and later-slice obligations.
- The existing P01 in-flight authorization boundary remains applicable; authorization is rechecked at tool execution, but this does not promise cancellation of an operation already authorized and started.
- The full backend run emitted one existing Starlette/httpx deprecation warning. No dependency was changed to suppress it.

## 6. Approval and next action

- **Implementer:** Current S02 implementation session.
- **Independent reviewer:** Pending. Must be a separate GOV-001 session with no S02 implementation participation; disclose prior review participation and available model/session provenance.
- **Founder:** S01 and S02 acceptance and S03 implementation authorization are recorded in `FOUNDER_APPROVALS.md`.
- **Definition of Done:** S02 slice accepted after exact-revision CI, independent R4 review and founder acceptance. P02 phase Definition of Done remains open.
- **Next action:** Implement the authorized S03 Cloud reference adapter and first native conversation path using synthetic data and deterministic transport simulations. No paid provider execution or credential provisioning is authorized yet.
