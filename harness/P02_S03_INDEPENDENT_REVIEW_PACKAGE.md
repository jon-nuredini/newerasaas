# P02-S03 Cloud Intelligence independent review package

## Final technical disposition recorded - 2026-12-22

The founder reports a separate GOV-001 **APPROVE** for activation preparation on candidate `b0c79abefa6154111a111f0b6da1199ef0848239`, covering source revision `adb09c7270a97dfff639b43bd12e2ad0f118ed9b`. Reviewer provenance supplied by the founder: GPT-6 Codex, session `01a29fdd-248a-7713-ac26-39696de8bf47`; the reviewer did not participate in S03 implementation. Exact-revision GitHub Actions run `51182843190` passed Windows native, Linux desktop and restricted PostgreSQL jobs. This is technical activation approval, not formal S03 acceptance.

At the current local observation, the candidate and remote branch match, the worktree is clean, one Foundation window reports Backend connected, both S02/S04 Docker PostgreSQL containers are healthy, and the existing Windows PostgreSQL 17 service is running. The DPAPI helper status reported no credential configured and zero budget reservations. No key was inspected, provisioned or transmitted and no provider request was made.

Preserved limitations: implementation-session native Stop evidence raced with completion, so native mid-stream cancellation still needs a controlled reproduction; deterministic simulations are not live AI evidence; English/Albanian reliability, live-provider groundedness/latency/cost and live native-provider execution remain unmeasured. The application budget is a local estimate, not a provider billing guarantee. No formal S03 acceptance is recorded.

## Review status

This package is prepared for a separate GOV-001 review. The implementation session has not reviewed or approved its own R4 changes. Live API execution was not authorized and is not represented as completed evidence.

## Revisions and scope

- Branch: `codex/p02-intelligence`.
- Accepted main baseline: `b46273c3054ca89a228429cea5947929c2a25c8b`.
- Accepted S02 review baseline: `566dc63a1d36f39db7f66e79d7801ec4178be4b1`.
- Exact S03 source candidate: `9e31de024b7b7a01a9c42c1ce3dadc9637a6336e`.
- Local native conversation remediation source candidate: `adb09c7270a97dfff639b43bd12e2ad0f118ed9b`.
- Exact-revision CI run: `51161422544`, blocked before job startup by GitHub's account payment/spending-limit restriction. No hosted test step ran.
- Latest observed hosted run: `51173600477` targeted prior remote source `909e531565989741c508b12803f78d028bbcd455`; all three jobs failed before executing any steps. No CI run has been performed against the local remediation source.
- Exact activation-preparation source candidate: `fd1ef136a947a51e63f6b0ffb60826f482ec4449`.
- This package and reviewer prompt are a local unpushed handoff following the remediation source revision. Verify the exact handoff commit and remote branch tip before review. Do not treat blocked CI runs as passing.
- Scope: OpenAI Responses adapter, shared orchestrator integration, development-only synthetic route, credential environment isolation, native typed streaming/cancellation, UI conversation state, tests and decision/validation documentation.

Read `docs/roadmap/P02_INTELLIGENCE_SPEC.md`, ADR-010, ADR-011, P01 transport/security decisions, S02 accepted review and validation evidence, plus `harness/P02_S03_VALIDATION_REPORT.md`.

## Changed code areas

- `services/backend/intelligence/openai_responses.py`: fixed provider endpoint, Responses request translation, SSE event normalization, complete tool-argument handling, usage and error normalization.
- `services/backend/intelligence/orchestrator.py`, `contracts.py`, `observability.py`: normalized provider usage, tool call reference round-trip and server-side orchestration events.
- `services/backend/s04/dev_app.py`: development-only conversation route, trusted S04 actor and organization resolution, synthetic read-only tool registry and SSE output.
- `services/backend/s04/dev_app.py`: `/health` now probes PostgreSQL with the restricted application engine. An unavailable database produces a generic correlated 503 and sanitized diagnostic metadata rather than a false connected state.
- `services/backend/s04/dev_intelligence_simulator.py`: delayed synthetic streams retain bounded cancellation polling but no longer exceed the unchanged orchestrator model deadline before emitting all response chunks.
- `services/backend/tools/s04_dev_supervisor.py`: Cloud key/model/enablement settings passed to backend only and removed from Tauri/Vite environment.
- `services/backend/s04/dev_cloud_security.py` and `tools/manage_s03_cloud_credential.py`: Windows user-scoped DPAPI credential storage, restricted ACL, replacement/removal and an encrypted persistent development request budget. No real key is included or required for tests.
- `services/backend/s04/dev_intelligence_simulator.py`: explicit deterministic no-network/no-business adapter for native development simulation only.
- OpenAI adapter budget enforcement: persisted request/input-proxy/output reservations made before transport dispatch; local limits and provider-reported usage remain distinct.
- `apps/desktop/src-tauri/src/transport.rs` and `main.rs`: debug-only typed fixed-origin authenticated streaming commands, bounded event/response/deadline/capacity, stop operation.
- `apps/desktop/src-tauri/capabilities/main.json`: added only event listen and unlisten permissions for the main window so the existing native streaming event path can subscribe; no frontend event-emission permission was added.
- `apps/desktop/src/app/components/Composer.tsx`, `workspaceApi.ts`, `App.tsx`, and styles: user/assistant messages, incremental event rendering, stop action and safe production-disabled behavior.
- Existing production source allowlist and artifact test: ensure S04 development API and OpenAI adapter are excluded.

## Implementation-session evidence

The full backend suite for local remediation source `adb09c7270a97dfff639b43bd12e2ad0f118ed9b` passed 156 tests against restricted PostgreSQL 17.12. Desktop validation on the same implementation session passed 17 frontend tests, Rust format check and 18 Rust tests with one pre-existing opt-in native integration test ignored, production frontend build, and a zero-result `npm audit --audit-level=moderate`. Production artifact exclusion passed for 3 artifacts. New backend regression assertions cover database-dependent health and completion of the full delayed stream. Synthetic DPAPI storage, ACL, replacement/removal, corruption and budget tests passed. These are implementation-session results, not independent verification.

No paid or external provider request was run. Provider transport used HTTPX `MockTransport`; frontend tests used event simulation. During native reproduction, the UI showed backend connected while the separately required S04 PostgreSQL container was stopped. The request failed during authoritative context resolution before orchestration or stream serialization; sanitized diagnostic evidence was `s03.context/context_resolution_failed/OperationalError`, correlation `e8acc866-d292-49b9-a8f9-6410ed141366`. Starting the documented existing S04 container, without removing or recreating its volume, enabled three consecutive native deterministic turns to render and retain assistant text. A delayed native run then rendered its first chunk and failed because the simulator's three per-chunk 20 × 180 ms loops exceeded the 6-second model deadline. The corrected four-interval loop passed the full-stream regression, and a final-code delayed native run showed incremental text and a retained completed response. A native Stop action was exercised, but one final-code attempt raced with completion; do not treat that trial as proof of cancellation during streaming. The independent reviewer should reproduce cancellation. Publication of the local source candidate is paused while the GitHub account restriction remains unresolved. No live-model quality, Albanian accuracy, production privacy, or native live-provider behavior is established.

## Mandatory adversarial focus

1. Confirm reviewer did not participate in S03 implementation or remediation and disclose model/session provenance and previous P01/S02 participation.
2. Verify fixed provider destination, no redirects/proxy, bounded request and event limits, safe errors, key absence from frontend/Tauri/process arguments/repository/logs, and explicit default-disabled behavior.
3. Challenge model and provider identifier configuration, routing-policy derivation, Cloud consent/data policy, local-only no-transmission behavior, and prevention of unintended cloud fallback.
4. Inspect complete streaming tool argument handling, unknown/malformed tool names and arguments, duplicate/multiple calls, event order, incomplete streams, prompt injection, tool output as untrusted data, and provider call-reference round-trip.
5. Confirm only registered synthetic read tools are exposed and P01 actor, membership, role, entitlement, tenant/RLS and read-only transaction controls remain authoritative. Inspect actual before/after PostgreSQL state and cross-tenant denial.
6. Inspect deadline, cancellation, close, late events, event-buffer limits, active capacity, disconnect behavior and provider charge residuals.
7. Inspect native IPC command argument allowlist, fixed HTTPS endpoint and pinned server identity; verify frontend cannot choose URLs, auth headers, actors, roles, tools or provider credentials.
8. Verify app conversation event handling, stale organization isolation, failure behavior, production front-end guard and release-build exclusion of development authentication and routes.
9. Independently run focused deterministic tests and actual restricted PostgreSQL integration where possible. Distinguish mocks from actual provider/native execution.
10. Review exact-revision CI and all accepted S01/S02 evidence reused without unnecessary repetition.
11. Inspect DPAPI user scope and ACL enforcement, encrypted on-disk format, replacement/removal/corruption behavior, budget persistence and cross-process locking, pre-dispatch reservation semantics, output caps, usage accounting and production artifact exclusion. Confirm the helper never takes a key as a command-line argument or passes it through frontend/Tauri environments.
12. Reproduce native deterministic turns with the S04 database stopped and started. Verify database-unavailable health, then exercise ordinary and delayed streams and confirm all expected assistant chunks and terminal outcome appear after database readiness. Inspect the source/test for safe diagnostics and verify cancellation still works. Confirm no conversation event, authorization, credential or transport controls were relaxed. All prior native observations were implementation-session evidence, not independent verification.

## Targeted rental-tool failure remediation handoff - 2026-12-23

Review the local remediation diff on `codex/p02-intelligence`, based on the previously reviewed candidate `b0c79abefa6154111a111f0b6da1199ef0848239`. The remediation is not committed or published yet, so no new exact source hash or CI result exists. The original native failure reference is `6b940ee1`; its historical backend trace was not durably retained. Preserve the original live failure as a failed trial.

Implementation-session baseline reproduction failed with `event_after_proposal` when the OpenAI adapter emitted usage after a tool proposal. The corrected adapter buffers validated tool proposals until a successful provider completion, emits usage before proposals, then emits completion. Implementation-session deterministic evidence: the restricted PostgreSQL 17.12 rental-read round trip passed; the full backend suite passed 158 tests. All provider transport in these tests is `httpx.MockTransport`; it is not live provider evidence. Persistent budget state later differed from the historical snapshot by two reservations and reported-usage deltas. Timing and cause are unknown and no reset/refund was attempted. This unexplained change is a review focus and blocks another live request pending founder direction.

Focused independent verification should:

1. Verify the actual provider stream lifecycle against current official Responses API documentation, including fragmented argument events, call ID retention, completed function-call items, response completion, usage ordering, malformed/incomplete status, and failure/cancellation before completion.
2. Confirm an incomplete, failed, cancelled, or malformed provider response cannot dispatch a buffered tool proposal.
3. Reproduce the original stream-validator failure against the baseline if feasible, then verify that the corrected integration reaches the authorized rental read and continuation using actual restricted PostgreSQL 17.12.
4. Inspect actual authorization and entitlement checks, tenant isolation, read-only database enforcement, continuation construction, and persisted state before and after the deterministic test.
5. Inspect all added diagnostics and the development stderr handler for bounded fields, redaction, prompt/payload/credential exclusion, and production artifact separation.
6. Confirm no provider network request was sent by the deterministic tests and independently investigate the observed budget snapshot discrepancy without reading credential material or changing the ledger.
7. Inspect the complete source and documentation diff and run exact-revision CI after a reviewable candidate is published.

Do not treat this implementation-session evidence as independent verification. Do not authorize or perform a live retest, reset budget reservations, accept S03, or begin S04 without the separately required founder authorization and review outcome.

## Budget attribution and test isolation update - 2026-12-23

The S03 test runner previously inherited its parent environment, including an API-key-named variable that was present in the shell. The key value was not read. Cloud enablement and model variables were absent. The runner now removes the provider key, Cloud enablement, model, and deterministic-provider variables from the pytest child. `test_s03_supervisor_environment.py` verifies the removal and continued restricted PostgreSQL DSN injection. The new isolated full backend run passed 159 tests against disposable PostgreSQL 17.12. Immediately before and after, the persistent DPAPI ledger was identical: 5 requests, 7,159 input-byte proxy units, 6,000 reserved output tokens, `$0.03236925`, and 1,605/314 provider-reported input/output tokens. Its atomic-replacement timestamp remained `2026-12-23T16:03:08.6302841Z`. This verifies the latest test run did not change the ledger.

Historical attribution remains unresolved. The encrypted file has aggregate counters only, no per-request records, and process-creation logs around its write were unavailable. The current desktop/HMR/PostgreSQL processes started later. The owner must inspect provider Usage records around `2026-12-23 16:03Z` if they want external-call corroboration. No credential was read, no external provider request was sent, and the ledger was not reset or modified. Review prospective isolation separately from attribution of the older counters. Do not resume live Cloud requests until the discrepancy has an evidence-based disposition.

### Published candidate and CI update

The source correction was published as `862f4d79cda932e90517c9ba9ada2982f332aaf9`; the candidate and handoff revision at the time of exact-revision CI was `e42307df5d9477865b3c3d7ad65d34b03d797255`. GitHub Actions run `51382032365` passed all jobs: Windows `checks`, Linux `desktop-linux`, and `postgres-security`. The run covered native builds, frontend checks, Python backend tests, restricted PostgreSQL validation, dependency checks, and production artifact validation. A Node 20 action deprecation annotation was emitted because those actions were run under Node 24; no job failed for it. These revisions and results replace the preceding local-unpublished status. Source remains unchanged after the recorded source commit. The historic budget discrepancy remains unresolved and is a required review topic.

## Required reviewer output

Return a GOV-001 verdict: APPROVE, REQUIRE CHANGES, REJECT or BLOCKED. Findings must include severity, source location, concrete failure mechanism, reproduction, impact, minimum correction and blocking status. Separate source defects, missing native deterministic execution, missing live evidence and deferred S04/S07 obligations. Do not mark S03 accepted, authorize S04 or claim production readiness.

## Targeted execution-integrity remediation handoff - 2026-12-23

The founder reports that the separate GOV-001 review of candidate `20b86b44af220bd485504f622e9622f2cef64c10`, source `862f4d79cda932e90517c9ba9ada2982f332aaf9`, CI `51384663961`, returned **REQUIRE CHANGES**. It verified the earlier event-ordering fix and identified REV-01, conflicting final function-call identity, and REV-02, diagnostic sink exceptions interrupting execution. Historical request attribution is a distinct blocker. Reviewer identity and session details were not supplied with this disposition.

Implementation commit `f78b1bd009180f288cd2f55355f28c4e30a985b9` contains the scoped corrections and deterministic tests. Review the exact branch-head handoff and verify it descends from this source commit without unrelated source changes. The validation report records the details and the 180-test full backend result. Tests used deterministic provider transport and restricted PostgreSQL; they are not live-provider evidence. The active development ledger was not migrated or rewritten. Disposable v1-to-v2 migration tests preserve the historical aggregate exactly and create no historical request rows.

### Focused re-review scope

1. Confirm repeated function-call item ID, call ID, function name, finalized arguments and completion state cannot conflict or be overwritten; confirm sparse metadata is handled according to the provider event lifecycle.
2. Confirm duplicate item additions, malformed/failed/incomplete/cancelled responses cannot release a proposal, dispatch a tool or prepare a continuation; confirm valid fragmented arguments and successful completion still work.
3. Confirm diagnostic logger/stderr failures and a saturated bounded diagnostic queue cannot interrupt ordinary execution, while cancellation and process-control exceptions are not suppressed. Assess the documented best-effort drop behavior.
4. Inspect request-level reservation persistence, atomic aggregate updates, concurrency locking, one-time usage application, interruption recovery to uncertain outcomes, pre/post-dispatch cancellation, and fail-closed persistence behavior.
5. Verify v1 aggregate migration on disposable copies preserves 5 requests, 7,159 input-byte proxy units, 6,000 output tokens, `$0.03236925` estimated reservation, and 1,605/314 provider-reported input/output tokens without fabricating historical request records.
6. Verify deterministic tests did not change the active development ledger; do not inspect the configured credential or make provider requests.

REV-01 and REV-02 are **implemented, pending independent verification**. Historical attribution remains **UNRESOLVED** and live evaluation remains blocked. Do not mark findings VERIFIED CLOSED, authorize a live retest, accept S03, or begin S04 based on this implementation-session evidence.

The source commit is `f78b1bd009180f288cd2f55355f28c4e30a985b9`; documentation handoff `63e61f54f103aee25a281280696271cebd7700a3` was published and passed exact-revision CI run `51395778887` on Windows, Linux, and restricted PostgreSQL. Verify the current final handoff and its own exact-revision CI before review.
