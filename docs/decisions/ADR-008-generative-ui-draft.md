# ADR-008 - Schema-driven generative UI

**Status:** Approved conditionally - founder authorization in P00 GENESIS / P01 FOUNDATION S01 implementation request; subject to documented limitations  
**Owner:** Founder

## Context and proposal
Represent pages using versioned, validated definitions with an allowlisted component and data-binding registry; generated content cannot execute code or arbitrary SQL. Persist navigation and page versions only through authorized trusted services. Implementation is deferred to the approved UI phase.

## Evidence and alternatives
EXP-001 rejected malformed and unsupported toy component definitions. It did not build persistent pages, authorization-aware bindings or a complete renderer. Fixed hand-built screens are simpler and a useful fallback; arbitrary code generation creates a substantially wider trust boundary.

## Tradeoffs, assumptions and reconsideration
Schema constraints limit expressiveness and demand compatibility/versioning. Test actual interactions, permissions, malformed bindings, persistence, restore and accessibility before claiming capability. Reconsider schema scope if evidence shows business needs cannot be served safely without excessive complexity.
