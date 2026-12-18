# ADR-007 - Model-independent intelligence boundary

**Status:** Approved conditionally - founder authorization in P00 GENESIS / P01 FOUNDATION S01 implementation request; subject to documented limitations  
**Owner:** Founder

## Context and proposal
Define a provider-neutral boundary for explicit Cloud AI and Local AI selection, capability negotiation, cancellation and data-routing policy. Implement live model integration only in a later approved phase. Do not silently fall back to cloud.

## Evidence and alternatives
EXP-001 used a mock provider and an untrusted local service; no live cloud or local inference was tested. A provider-specific integration is initially simpler but can leak its semantics into core orchestration. Client-mediated local inference and a local companion are candidate transports, not tested solutions.

## Tradeoffs, assumptions and reconsideration
The hosted backend cannot directly access customer localhost. Preserve server-side validation of every proposed action; do not trust client-reported results as authoritative business records. Reconsider the adapter or transport based on P02 live model capability, safety, data routing, hardware, latency and cost evidence.
