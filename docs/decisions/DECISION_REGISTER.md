# Decision register | CL-DEC-001

**Purpose:** Distinguish founder-stated constraints from recommended engineering choices. This pack does not claim formal sign-off of technical proposals. Record dated approval/evidence for new decisions; never rewrite history to hide a change.

**Approval update:** Founder approved ADR-001 through ADR-008 conditionally and approved the quality strategy and roadmap as the working baseline. Their documented open questions and numerical targets remain open; the table below preserves its historical classification. See `harness/FOUNDER_APPROVALS.md`.

| ID | Status | Decision | Owner / resolution |
|---|---|---|---|
| D01 | Confirmed intent | New universal adaptive agent-native business OS, not a FleetFlow rebuild or a chatbot wrapper | Founder; product docs |
| D02 | Confirmed intent | Business Intelligence and Proactive Operational Intelligence are primary marketing pillars | Founder; product goals |
| D03 | Confirmed intent | AI composes functional pages/forms, adapts navigation and learns approved company workflows | Founder; core idea |
| D04 | Confirmed scope | One desktop application first; no separate web/mobile clients initially | Founder |
| D05 | Working baseline | Windows-first; other OS rollout deferred; confirm supported versions | Founder + Codex, P00 |
| D06 | Confirmed scope | Cloud AI and Local AI selectable options; monthly recurring subscription, no one-time license | Founder |
| D07 | Deferred | Payment processor, prices, tiers, seat/usage policies and trials; no provider chosen | Founder, before commercial launch |
| D08 | Proposed guardrail | No silent cloud fallback; local inference is distinct from data hosting; full offline/on-prem and hybrid deferred | Founder + architecture review, P00/P02 |
| D09 | Proposed architecture | Modular monolith, typed tools, deterministic operations, schema-driven trusted UI, external policy enforcement | P00 approval and later contract refinement |
| D10 | Proposed stack | Tauri/React/TypeScript, FastAPI/PostgreSQL; alternatives permitted if evidence supports | P00 desktop and foundation feasibility |
| D11 | Open | Exact topology, secure local inference transport, identity/auth provider, tenant schema and app DB roles | P00 initial boundary decisions; P01 detailed design; P02 local transport evidence |
| D12 | Open | Supported local/cloud model/provider and hardware matrix; quotas, latency, cost | P02 measured eval, revisit P10/P11 |
| D13 | Proposed scope | Rental first reference, agency contrast early, retail stress; actual pilot sector undecided | Founder, P00/P10 |
| D14 | Open | Desktop installer/update/signing strategy, minimum OS/hardware, native permission matrix | P00 feasibility, P01 baseline, P11 release |
| D15 | Open | Billing entitlement minimal boundary and expired/unavailable status behavior; actual billing policy deferred | P01 fixture design; P11 commercial decision |
| D16 | Open | Voice implementation timing, brand/name, detailed design system, onboarding UX | As affected phase requires; voice not a P01 gate |
| D17 | Proposed standard | Quality pack, phase plan, risk rules, proposed numeric targets; no tests run | Founder P00 approval, phase-level targets before testing |
| D18 | Open | Independent review mechanism, CI hosting, access to actual hardware/providers, budget | P00/P01 before affected R3/R4 readiness; no implicit spending |
| D19 | Open | Hosting, privacy and data retention/export, backups, regulatory and commercial obligations for pilot | Architecture constraints early; finalize before real data/pilot |
| D20 | Confirmed philosophy | Ideas evolve during work; strict correctness/safety with evidence-based revision of solutions | Founder |
| D21 | Confirmed S04 development boundary | Rust Tauri mediates only typed protected operations over fixed-origin HTTPS, pinning an ephemeral development CA and validating the backend's separate IP-scoped server leaf; synthetic test identity remains development-only and server-authoritative | Founder S04 transport directive; ADR-009 |

## ADR workflow
Use [ADR template](ADR_TEMPLATE.md) for significant technical choices. Record status Draft/Approved/Superseded, date, owner, evidence and alternatives. Update relevant canonical docs and tests when approved. Unresolved future decisions are not blockers to unrelated work. A required immediate decision is a blocker only for the affected implementation/readiness gate. First Codex task is review, not resolution by fiat.
