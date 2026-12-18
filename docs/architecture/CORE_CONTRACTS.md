# Core contract requirements | CL-ARCH-002

**Status:** Initial design requirements, not finalized JSON schemas, routes or executable contracts. Use versioned machine-readable schemas and tests once the relevant phase is approved. Do not copy this into production as unreviewed APIs.

| Contract | Minimum semantics | Initial milestone |
|---|---|---|
| Actor/tenant context | Trusted actor and membership, company scope, effective permissions, correlation and request context; derive server-side | P01 |
| Entitlement decision | Tenant, allowed capability, decision/reason, status freshness; authoritative service, not model/client | P01 mock boundary |
| Business entity/capability | Stable domain/entity IDs, typed fields/relations, validation, supported action metadata and invariants; tenant ownership | P01/P02 minimal; P04 fuller |
| Tool request/result | Version, tool ID, validated arguments, action kind, idempotency/correlation, approval reference where required; result status/data/evidence and safe errors | P02/P05 |
| Model request/result | Provider/mode, capability schema, minimized context, time/iteration budget, streamed events, structured proposals; telemetry and cancellation | P02 |
| Generative UI | Schema version, trusted component type/props, data binding ID, permitted action IDs, layout, scope and navigation; validated before persist/render | P03 |
| Business events | Event ID, tenant, actor/source, event type/version, subject reference, occurrence time, provenance, deduplication and correlation | P01/P05 minimal |
| Metrics and evidence | Definition/version, scope, time zone, period, currency/unit, provenance, deterministic values, comparable basis, freshness and limitations | P06 |
| Proactive finding | Rule/model version, evidence, observation window, priority, confidence/uncertainty, dedup key, expiry/resolution, intended recipients | P07 |
| Knowledge | Fact/observation/preference/policy distinction, source, tenant/user scope, timestamps, verification status, authority, version, supersession and retention | P04 minimal/P08 |
| Workflow proposal | Evidence, steps referencing approved tools, trigger, inputs, permission context, dry-run, risk, approval/version, execution and disable path | P09 |

## Execution invariant
The model proposes a request; trusted runtime validates schema and authorized identity; policy + entitlements + domain rules determine whether the request may run; sensitive writes get an approval bound to tenant/actor/arguments/version/expiry; state rechecked at execution; transaction commits once or fails safely; result and audit evidence are returned. Never report success until authoritative execution confirms it. For uncertain external outcomes reconcile before retrying. Cancellation is not guaranteed rollback after commit.

## UI invariant
Generated definitions describe composition, not executable source code. Validate schema and component catalog, bound sizes/depth, reject unknown or unauthorized data/actions, and ensure server authorization for every action. Distinguish transient UI from versioned page config. A page uses a trusted data-source identifier and typed filter parameters, not model-generated SQL. A failed save leaves prior navigation intact; no destructive rollback of committed external actions implied.

## Intelligence and learning invariant
Use deterministic data calculations and ground model explanations in evidence identifiers. Missing data is not zero. Use explicit clocks, locale, units and comparable periods. Proactive findings must be reproducible or assessable against labeled cases; do not equate prediction with fact. Observations never automatically become policy or widen permissions. Retrieval must honor current access and correction/deletion.

## Compatibility
Version contracts at boundaries; reject unsupported versions or implement explicit compatibility adapters. A schema change requires approved ADR/spec change, impact analysis, test updates and migration/recovery where needed. Do not build every listed contract in P01; create the smallest one required for the next verified slice.
