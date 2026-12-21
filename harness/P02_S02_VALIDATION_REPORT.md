# P02-S02 Bounded Conversation Engine Validation Report

## 1. Decision

- **Verdict:** BLOCKED for S02 readiness pending exact-revision CI, separate GOV-001 R4 review and founder acceptance. Executed change checks listed below PASS.
- **Validation level:** Change / P02-S02 candidate.
- **Date:** 2026-12-21.
- **Branch / base:** `codex/p02-intelligence`, accepted main `b46273c3054ca89a228429cea5947929c2a25c8b`.
- **Source candidate:** `b896dc56b539e30a9cc183d7fa6b07cfaed88767`, published to `codex/p02-intelligence`; final documentation handoff hash is pending.
- **Risk:** R4. The slice crosses model-output validation, business tool authority, P01 authorization, tenant isolation, provider routing and cancellation boundaries.
- **Summary:** Implemented a bounded provider-independent engine, strict adapter lifecycle validation, trusted correlation registry, versioned read-only tool registry, P01 execution-time authorization, rental and agency synthetic reads, redacted observability and trajectory-evaluation fixtures. No live provider, paid API call, credential, model download or inference runtime was introduced. Deterministic adapter/test evidence is not live-model evidence.

## 2. Acceptance criteria

| Requirement | Expected outcome | Evidence | Status |
|---|---|---|---|
| S01 acceptance prerequisite | Record the accepted reviewed S01 candidate, exact CI, separate reviewer and founder decision | `P02_S01_VALIDATION_REPORT.md` and `FOUNDER_APPROVALS.md` | PASS |
| Stream lifecycle integrity | Validate initial event, run/provider/model identity, sequence, proposal ordering, one terminal, no post-terminal events and incomplete streams; never dispatch on an invalid/incomplete proposal | `tests/test_s02_orchestration.py` adversarial stream cases | PASS |
| Trusted correlation | Correlation is backend-originated, stable for run/model/tool/error events, isolated across concurrent runs and cleaned up | Interleaved run test and registry cleanup assertion | PASS |
| Tool authority | Trusted allowlist, strict argument/result schemas and versions, read-only registration, unknown tool rejection and no model-controlled identity/tenant/role/entitlement | Unit and orchestration negative cases | PASS |
| P01 authorization and tenant isolation | Recheck role and entitlement at dispatch; restricted PostgreSQL application role returns only authorized rows in both tenants/domains; foreign identifiers return no data | Actual PostgreSQL 17.12 tests, authorized positive reads and state assertions | PASS |
| Direct and indirect injection resistance | Untrusted model/tool content cannot create authority or invoke writes; denied proposals have no persisted effects | Adversarial unknown/malformed/authority-field tests and seeded indirect injection scenario using PostgreSQL state before/after; a deliberately misregistered read handler attempted an INSERT and PostgreSQL read-only transaction rejected it | PASS |
| Bounded lifecycle | Enforce input, output, context, event, iteration, tool-call, concurrency and time limits; cancellation, timeout and late results terminate safely | Focused async timeout/cancel and repeated-proposal tests | PASS |
| Observability | Correlated metadata remains useful; prompts, result payloads, seeded secret and exception text are absent from diagnostics | Redaction tests in `test_s02_orchestration.py` | PASS |
| Production artifact separation | Include reusable engine source modules; exclude fake adapters, scenario fixtures and evaluation-only module; do not add a production conversation route/auth path | `test_s02_artifact.py` builds and inspects the production archive | PASS |
| Evaluation foundation | Versioned scenarios contain trusted context, permitted/prohibited tools, argument constraints, authorization expectation, state invariant and execution budget; trace checks tool trajectory and lifecycle | `tests/evaluations/s02_scenarios.json` and evaluation tests | PASS |
| Live Cloud/Local quality, provider credentials, cost or hardware inference behavior | No live integration is authorized in S02; deterministic fake cannot establish these outcomes | No live-provider tests run | N/A for S02; later P02 obligations |
| Independent R4 review and founder acceptance | Separate reviewer inspects exact published implementation and evidence, then founder decides | Pending | BLOCKED |

## 3. Executed checks

| Check | Command / procedure | Result | Status | Evidence / limitation |
|---|---|---:|---|---|
| Focused S01/S02/artifact checks | From `services/backend`: `\.venv\Scripts\python.exe tools\run_local_validation.py tests/test_s02_orchestration.py tests/test_intelligence_contracts.py tests/test_s02_artifact.py` | 50 passed | PASS | Final focused run after direct/indirect injection and database read-only safeguards; uses local isolated PostgreSQL for integration cases. |
| Full backend suite | `\.venv\Scripts\python.exe tools\run_local_validation.py` | 118 passed, one existing Starlette/httpx deprecation warning, 64.35s | PASS | PostgreSQL 17.12; restricted application credentials and synthetic resources used by integration fixtures. Includes the existing P01 security tests and S01 tests. |
| Frontend regression | `npm test -- --run` | 14 passed | PASS | S02 made no frontend changes. |
| Frontend production build | `npm run build` | Exit 0 | PASS | Vite 6.4.6; no frontend source was changed by S02. |
| Rust regression | `cargo test --locked` | 16 passed, 1 ignored | PASS | The ignored test is the pre-existing opt-in native transport/PostgreSQL integration test, unrelated to backend-only S02 changes. |
| npm dependency advisory check | `npm audit --audit-level=moderate` | 0 vulnerabilities | PASS | No dependency manifests or lockfiles changed. |
| Backend dependency audit | Locked CI dependency advisory check | PASS | PASS | PostgreSQL security job passed the locked dependency advisory check; local pip-audit was unavailable. |
| Exact-revision Windows/Linux/PostgreSQL CI | GitHub Actions `50914942563` on source `b896dc56b539e30a9cc183d7fa6b07cfaed88767` | Windows `checks`, Linux `desktop-linux`, and `postgres-security` all passed | PASS | Windows Tauri native build, artifact check and backend suite passed; Linux frontend/Rust builds and tests, advisory checks and artifact check passed; restricted-role PostgreSQL validation and dependency advisory check passed. A Node.js 20 action deprecation warning remains for checkout@v4 and setup-python@v5 running on Node.js 24. |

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
- **Founder:** S01 acceptance and S02 implementation authorization recorded; S02 acceptance pending.
- **Definition of Done:** Not satisfied until exact-head CI, independent R4 review and founder S02 acceptance.
- **Next action:** Complete scoped diff/security review, publish to `codex/p02-intelligence`, verify exact-revision CI, then hand the exact published revision to a separate reviewer. Do not begin S03 before S02 acceptance.
