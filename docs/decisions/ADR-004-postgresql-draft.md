# ADR-004 - Relational database and migrations

**Status:** Approved conditionally - founder authorization in P00 GENESIS / P01 FOUNDATION S01 implementation request; subject to documented limitations  
**Owner:** Founder

## Context and proposal
Propose PostgreSQL, versioned migrations, least-privileged application roles, explicit tenant ownership and relational constraints for P01. Migration tooling and exact versions require selection and pinning in the approved implementation slice.

## Evidence and alternatives
EXP-001 did not run a database or test isolation. PostgreSQL is a proposed choice, not experimentally verified. SQLite is a simpler local alternative but introduces a different concurrency and deployment path; no comparative experiment has been done.

## Tradeoffs, assumptions and reconsideration
PostgreSQL adds local setup and operational complexity. Do not assume row-level security alone is sufficient: prove isolation with actual application credentials and independent authorization checks. Reconsider if reproducibility, operational cost or measured requirements favor a simpler supported approach without weakening invariants.
