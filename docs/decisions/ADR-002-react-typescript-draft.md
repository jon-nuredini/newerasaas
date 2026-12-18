# ADR-002 - Frontend

**Status:** Approved conditionally - founder authorization in P00 GENESIS / P01 FOUNDATION S01 implementation request; subject to documented limitations  
**Owner:** Founder

## Context and proposal
Propose React and TypeScript for the desktop renderer, with domain and security decisions outside the UI. Use a small accessible workspace shell in P01.

## Evidence and alternatives
EXP-001 compiled the frontend and rendered actual native WebView streaming and errors. Other typed frontend frameworks or native Windows UI are alternatives; no comparative user study was performed.

## Tradeoffs, assumptions and reconsideration
TypeScript does not validate untrusted runtime data by itself; accessible desktop interaction and durable generated pages were not established. Avoid a bespoke design system in P01. Reconsider on evidence of accessibility, performance, maintainability or native integration limitations that cannot be reasonably resolved.
