# ADR-011 - OpenAI Cloud reference adapter for P02-S03

**Status:** Accepted for the S03 implementation boundary; live billable execution remains unapproved
**Owner:** Founder
**Related:** ADR-006, ADR-009, ADR-010, P02 Intelligence specification

## Context

P02-S03 needs an initial real Cloud provider behind the accepted model-independent adapter and orchestration contracts. The desktop must not call a provider directly, and a provider response must not gain authority to choose identity, tenant, permissions, or execute tools. The founder explicitly selected OpenAI as a reference Cloud provider for implementation. No API credential, billable request, or production data routing is authorized by that selection.

## Decision

- Implement an OpenAI adapter in the backend using the fixed Responses API endpoint and the repository's existing pinned `httpx` dependency. Keep provider-specific request, SSE parsing, function-call aliasing, usage and error translation inside the adapter.
- Use `store: false`, bounded request/stream timeouts, bounded event and argument sizes, no redirects, and no environment proxy inheritance. Do not log provider request bodies, provider error bodies, or credentials.
- Register only the existing server-owned read-only synthetic rental and agency tools. The adapter may return proposals only. The shared orchestrator performs schema checks, execution-time authorization, tenant enforcement and database reads.
- Enable the Cloud route only in the opt-in S04 development composition when the explicit Cloud flag, model setting and backend credential are all present. The supervisor passes provider credential settings to the backend process only; it removes them from the Tauri/Vite environment.
- Keep Cloud mode off in the composer until the user explicitly selects it for the current conversation. Organization changes reset that selection. A production frontend cannot enable or submit Cloud requests.
- Cloud routing requires the trusted execution context's `CLOUD_ALLOWED` policy. Local-only routing fails before network transmission. S03 development execution is restricted to synthetic records.
- Keep the model identifier configurable. Do not add persistent conversation storage, automatic retries, hybrid routing, business mutations or a provider-direct frontend path.
- Native IPC accepts only an organization UUID and bounded user message. The native layer uses a fixed HTTPS origin and authenticated session held in native memory. It streams normalized backend events to the UI and supports explicit cancellation; it does not replace server authorization.

## Reference model candidate

The first live-validation candidate is `gpt-5.4-mini-2026-03-17`, as a configurable snapshot rather than a universal product default. Current official documentation lists Responses API, streaming, function calling and structured outputs support. The current listed standard rates are USD $0.75 per 1M input tokens and USD $4.50 per 1M output tokens. These figures must be checked again before any paid trial. No live benchmark, Albanian quality result, latency result or business reliability claim is established by this choice.

- [GPT-5.4 mini model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
- [Responses streaming guide](https://developers.openai.com/api/docs/guides/streaming-responses)
- [Function calling guide](https://developers.openai.com/api/docs/guides/function-calling)
- [API pricing](https://developers.openai.com/api/docs/pricing)

## Alternatives considered

- **Provider SDK:** Deferred. The existing pinned HTTP client can implement the narrow transport without adding an SDK or importing provider objects into core contracts.
- **Chat Completions API:** Not selected for this adapter because the current Responses API documents the needed streaming and function-call event model.
- **Frontend provider requests:** Rejected because that would expose credentials and bypass the backend orchestrator and authorization boundary.
- **Live requests during S03 implementation:** Not performed. Founder approval of a paid-use budget and secure credential setup is still required.

## Residual risks and future obligations

The provider's remote inference may continue or accrue charges after a local cancellation or interrupted stream. The backend cannot force remote termination beyond closing its transport. Provider-side retention and processing terms must be reviewed before live customer data, which is outside this slice. The development key, if later supplied, is visible to the backend process and trusted same-user/administrator boundary; it is not protected from a compromised host. Production credential management, privacy review, usage accounting, abuse limits and provider failover remain future obligations.

## Validation required

Deterministic mocked HTTP transport must cover exact destination, request shape, credential non-disclosure in request payload/loggable errors, event translation, fragmented tool-call argument assembly/completion, malformed and unknown proposals, unsupported routing, timeouts, cancellation, provider failure, and call-reference round-trip. Backend integration must verify the actual restricted-role read path, tenant authorization, prompt-injection denial and unchanged state. Native validation must verify trusted HTTPS, event streaming, cancellation and recovery. Live evaluation is separate and requires explicit founder spend approval and repeated synthetic trials.

## Revision history

- 2026-12-21: Founder selected OpenAI as the initial reference Cloud adapter and authorized S03 implementation. Adapter implementation and deterministic tests do not authorize live billable use.
