# P01 implementation preparation | Draft, not approved

**Purpose:** Give Codex a concrete starting direction after P00, without guessing a final stack or creating production code prematurely. This is not the detailed approved spec and does not authorize any command.

## Before P01
- Founder reviews orientation, product baseline and QA/roadmap. Resolve any true P00 blockers. Approve immediate architecture ADRs (desktop feasibility, repository/stack, auth and tenancy, data boundaries, initial contracts, test tooling, minimal entitlement decision).
- With explicit approval, perform a small desktop feasibility spike if required: installed Windows tooling, app launch and controlled native boundary, streaming/cancellation, local runtime connectivity and network policy, packaging feasibility. Record actual versions, commands, resource measures and limitations. No real customer data, external accounts, paid requests, or unapproved installs. Decide Tauri vs alternative based on evidence; a spike is not production foundation.
- Prepare detailed P01 spec with phase template, measurable criteria, real commands once known, independent review plan and founder approval. Do not require every later schema or pricing decision now.

## Proposed implementation slices
| Slice | Working outcome | Map to P01 criteria |
|---|---|---|
| P01-S01 | Minimal pinned repository, repeatable dev setup, Windows desktop shell and backend health/error path; actual CI baseline | AC01, AC04 |
| P01-S02 | Real test database, migrations, identity/tenant membership and role context; synthetic rental/agency fixtures | AC01, AC02, AC03 |
| P01-S03 | Tenant-scoped read/create path with server policy and minimal mock/test entitlement boundary; deny foreign and unauthorized requests | AC02, AC03 |
| P01-S04 | Minimal workspace shell and redacted correlated traces, restart/network error behavior, relevant integration and desktop smoke tests | AC01, AC04 |
| P01-S05 | Phase validation, clean-start reproduction, migration/recovery test, independent R4 review and human approval | all P01 ACs |

Slices and ordering can be refined. Avoid building the full chatbot, dynamic UI, payment processing, model engine or custom design system in P01. No credentials in fixtures. Use real database roles for tenant tests. Do not rely on UI visibility to enforce access.

## Evidence matrix to finalize
- AC01: fresh setup under documented supported Windows environment, pinned versions, desktop launch and CI output; define startup/resource budgets after feasibility evidence.
- AC02: at least two tenants; owner/employee/denied role and authorized/denied entitlement fixture; direct ID tampering and denied tool/API paths; actual DB application roles; zero observed leaks or unauthorized committed effects.
- AC03: empty schema migration, upgrade existing fixture, constraints and transaction assertions, recovery procedure.
- AC04: trace correlation and redaction, safe desktop error behavior, no unexpected OS/network permissions. Verify actual user-facing shell rather than merely mocked browser rendering.

Use [P01 brief](phases/PHASE_01_FOUNDATION.md), [phase template](PHASE_SPEC_TEMPLATE.md), [quality strategy](../quality/QUALITY_STRATEGY.md) and [decision register](../decisions/DECISION_REGISTER.md). Record exact tests/thresholds in the approved detailed spec. This preparation draft is historical; consult the build ledger for current implementation and validation state.
