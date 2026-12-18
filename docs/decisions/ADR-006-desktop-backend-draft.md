# ADR-006 - Desktop to backend communication

**Status:** Approved conditionally - founder authorization in P00 GENESIS / P01 FOUNDATION S01 implementation request; subject to documented limitations  
**Owner:** Founder

## Context and proposal
Use a versioned authenticated HTTPS API between desktop and trusted application services; evaluate a bounded streaming transport for later agent interaction. For P01, use synthetic local development and an explicit identity boundary; no real customer data or external deployment.

## Evidence and alternatives
EXP-001 demonstrated unauthenticated HTTP loopback, mock streaming and one cancellation reaching the generator. It did not establish hosted HTTPS, authenticated requests, active-stream interruption recovery, or the local-model transport. WebSockets or server-sent events are alternatives; no protocol is approved here.

## Tradeoffs, assumptions and reconsideration
Loopback CORS/CSP do not authenticate processes. A production service must derive actor and tenant from trusted identity and recheck permissions; client-provided state and model output remain untrusted. Specify endpoint identity, TLS, timeouts and failure behavior before deployment. Reconsider transport on evidence about cancellation, ordering, connection recovery or security.
