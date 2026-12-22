# P02-S03 Cloud Intelligence independent review package

## Review status

This package is prepared for a separate GOV-001 review. The implementation session has not reviewed or approved its own R4 changes. Live API execution was not authorized and is not represented as completed evidence.

## Revisions and scope

- Branch: `codex/p02-intelligence`.
- Accepted main baseline: `b46273c3054ca89a228429cea5947929c2a25c8b`.
- Accepted S02 review baseline: `566dc63a1d36f39db7f66e79d7801ec4178be4b1`.
- Exact S03 source candidate: `9e31de024b7b7a01a9c42c1ce3dadc9637a6336e`.
- Exact-revision CI run: `51161422544`, blocked before job startup by GitHub's account payment/spending-limit restriction. No hosted test step ran.
- Scope: OpenAI Responses adapter, shared orchestrator integration, development-only synthetic route, credential environment isolation, native typed streaming/cancellation, UI conversation state, tests and decision/validation documentation.

Read `docs/roadmap/P02_INTELLIGENCE_SPEC.md`, ADR-010, ADR-011, P01 transport/security decisions, S02 accepted review and validation evidence, plus `harness/P02_S03_VALIDATION_REPORT.md`.

## Changed code areas

- `services/backend/intelligence/openai_responses.py`: fixed provider endpoint, Responses request translation, SSE event normalization, complete tool-argument handling, usage and error normalization.
- `services/backend/intelligence/orchestrator.py`, `contracts.py`, `observability.py`: normalized provider usage, tool call reference round-trip and server-side orchestration events.
- `services/backend/s04/dev_app.py`: development-only conversation route, trusted S04 actor and organization resolution, synthetic read-only tool registry and SSE output.
- `services/backend/tools/s04_dev_supervisor.py`: Cloud key/model/enablement settings passed to backend only and removed from Tauri/Vite environment.
- `apps/desktop/src-tauri/src/transport.rs` and `main.rs`: debug-only typed fixed-origin authenticated streaming commands, bounded event/response/deadline/capacity, stop operation.
- `apps/desktop/src/app/components/Composer.tsx`, `workspaceApi.ts`, `App.tsx`, and styles: user/assistant messages, incremental event rendering, stop action and safe production-disabled behavior.
- Existing production source allowlist and artifact test: ensure S04 development API and OpenAI adapter are excluded.

## Implementation-session evidence

The validation report records the exact commands and scope. Current local evidence includes 142 backend tests against the designated disposable PostgreSQL 17.12 fixture environment, 17 frontend tests, Rust tests (18 passed, one pre-existing opt-in native integration test ignored), frontend build and deterministic test transport. The backend SSE regression also rejects a single oversized line while bytes arrive. These are implementation-session results, not independent verification. Hosted exact-revision CI is blocked before jobs start; the reviewer should inspect the run and independently execute relevant checks as possible.

No paid or external provider request was run. Provider transport used HTTPX `MockTransport`; the desktop event path used frontend event simulation. No live-model quality, Albanian accuracy, production privacy, or native live-provider behavior is established.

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

## Required reviewer output

Return a GOV-001 verdict: APPROVE, REQUIRE CHANGES, REJECT or BLOCKED. Findings must include severity, source location, concrete failure mechanism, reproduction, impact, minimum correction and blocking status. Separate source defects, missing live evidence and deferred S04/S07 obligations. Do not mark S03 accepted, authorize S04 or claim production readiness.
