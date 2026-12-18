# ADR-005 - Modular monolith

**Status:** Approved conditionally - founder authorization in P00 GENESIS / P01 FOUNDATION S01 implementation request; subject to documented limitations  
**Owner:** Founder

## Context and proposal
Start with a single backend deployment unit with separate modules for identity, authorization, entitlements, domain services, persistence and observability. Interfaces define boundaries; deployable services are not created speculatively.

## Evidence and alternatives
EXP-001 demonstrates only a small local service, not a mature modular monolith. Microservices provide independent scaling and deployment but add distributed failure and operational complexity; a coupled single module is initially simpler but increases change risk.

## Tradeoffs, assumptions and reconsideration
Assumes one process meets early availability and workload needs. Verify module dependency direction, transaction boundaries and testability. Split deployment only when observed scaling, ownership, isolation or reliability needs justify the operational cost and approved contract changes.
