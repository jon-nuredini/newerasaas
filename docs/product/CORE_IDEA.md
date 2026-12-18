# Core idea | CL-PROD-001

**Status:** Founder-stated product intent, consolidated for review. The implementation mechanisms are proposals until approved.

## 1. Thesis
Traditional SaaS requires a business to adapt to the software's navigation and workflows. This product should progressively adapt its software to the business. A general-purpose intelligence interprets human intentions, interacts with authorized business capabilities, assembles functional UI and learns verified organizational context. It is not a chatbot bolted onto a fixed dashboard, a generic no-code builder, or a separate app per industry.

The experience is chat-first, not chat-only. Text is essential; voice is part of the longer-term interaction vision, with timing determined through evidence. Persistent workspaces, tables, forms, calendars and dashboards should be accessible directly whenever they reduce friction. A page created in chat can become a stable page in navigation, not a transient answer.

## 2. Representative scenarios (illustrative, not implemented)
| Intent | Expected behavior | Boundary |
|---|---|---|
| I have a new client. | Render an interactive form; prefill known fields, validate input, submit through a typed action. | Draft is not a committed record; enforce role and applicable confirmation. |
| John wants a car for the last five days of the year. | Resolve dates using company timezone/year and reservation semantics; query real availability; present eligible vehicle cards. | No implicit booking. |
| Reserve this vehicle and prepare a contract. | Resolve identity, preview details and obtain required approval; commit transaction once; generate approved document. | Recheck state, prevent conflicts and duplicate writes. |
| Create a calendar for my reservations; keep it in the sidebar. | Compose a trusted calendar definition, bind authorized data, save navigation and versioned page; restore after restart. | No arbitrary generated code, unapproved data binding or privilege expansion. |
| Why did we make less money this month? | Clarify revenue vs profit vs cash flow when material; calculate comparable periods and reconcile figures; visualize changes, explain evidence-supported drivers. | Distinguish facts, contributions and hypotheses. |
| What should I prioritize today? | Surface fresh operational signals, e.g. maintenance due within 7 days, conflicting bookings, unreserved cars, pricing opportunities; explain impact and next actions. | No automatic price changes or claims of guaranteed gains. |
| Our deposit is now €300. | Record a verified policy proposal and approval, scope/effective date, version and provenance. | Employee remarks and exceptions are not policy. |
| I do this report every Friday. | Learn repeated pattern, propose reviewable workflow, simulate and enable after approval. | Do not silently schedule or send external messages. |

Dates, counts and values above are examples. Availability must use explicit start/end semantics (including checkout time); the last five calendar days are Dec 27-31 in the applicable year, not five nights by assumption.

## 3. Universal intelligence + company-specific configuration
- Shared runtime: provider interface, tool orchestration, trusted UI composition, business model contracts, authorization, metrics and learning infrastructure.
- Company-specific Business DNA: terms, entities/relationships, approved policies, roles, workflows, metric definitions, workspace config and evidence-backed knowledge. Persist separately per organization, with explicit provenance and versions. User preferences may differ from company rules.
- Domain capabilities: deterministic implementations and adapters for actual invariants. A generic entity catalog alone cannot safely implement reservations, stock, accounting or regulated workflows. Domain functionality that does not exist must be reported unsupported, not improvised.
- Learning: retrieve verified knowledge; capture permitted events; identify patterns; propose changes; approve; validate; persist; observe outcomes; revise. Continuous learning is primarily memory and configuration, not automatic model weight retraining.

## 4. Product behavior
Initial onboarding gathers company goals, operational terminology, existing workflows and supported data mappings. Propose a baseline workspace for review; never infer authority merely from a document or conversation. Progressively suggest forms, pages and workflows from actual usage. Do not constantly rearrange established interfaces: offer predictable navigation, per-user/organization scope, preview, pin/unpin and reversible versions. Separate transient conversation UI from durable configuration. Company data and capabilities remain usable when changing between supported AI modes.

## 5. Test of the idea
A rental business and a digital agency should perform useful, different tasks on the same core version. A third retail fixture stresses design assumptions early. Measure setup effort, actual code changes, task success, corrections, business value and cost. Universality is an ambition to validate, not a claim of out-of-the-box support for every business. Build a new independent codebase; reuse knowledge from prior work, not an assumed FleetFlow repository or customer data.
