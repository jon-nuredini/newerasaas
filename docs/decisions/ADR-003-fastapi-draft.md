# ADR-003 - Backend technology

**Status:** Approved conditionally - founder authorization in P00 GENESIS / P01 FOUNDATION S01 implementation request; subject to documented limitations  
**Owner:** Founder

## Context and proposal
Propose Python and FastAPI for a typed modular application service with explicit policy and transaction boundaries. P01 uses isolated local development and synthetic data; production hosting is not decided.

## Evidence and alternatives
EXP-001 validated request schemas, ran nine in-process tests, and streamed mock output over loopback to the native app. It did not test production authentication, PostgreSQL, concurrency at scale or hosted deployment. A Node.js/TypeScript backend is a meaningful alternative with shared-language benefits.

## Tradeoffs, assumptions and reconsideration
Two implementation languages add maintenance costs; Python may ease AI integration but that advantage is not measured here. Confirm operational, transactional and team ergonomics during P01. Reconsider if isolation, integration, performance or maintenance evidence favors an alternative.
