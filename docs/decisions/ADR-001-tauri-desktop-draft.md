# ADR-001 - Windows desktop runtime

**Status:** Approved conditionally - founder authorization in P00 GENESIS / P01 FOUNDATION S01 implementation request; subject to documented limitations  
**Owner:** Founder  
**Scope:** Initial Windows desktop shell

## Context and proposed selection
Deliver one Windows-first desktop application. Propose Tauri 2, with minimal native capabilities and WebView2. Keep platform APIs behind a small adapter.

## Evidence and alternatives
EXP-001 launched a native window, exercised a local backend and produced an unsigned NSIS installer. Five process-close checks passed. One absent filesystem-plugin command failed; this is not proof of a complete ACL. Electron is an alternative with a different distribution and resource tradeoff; no comparable measurement was made.

## Tradeoffs, assumptions and reconsideration
Rust and WebView2 introduce toolchain and runtime dependencies. Packaged install/update, signing, recovery, supported Windows versions, full native authorization and actual total application memory remain unverified. Reconsider if supported Windows testing, security review, installation or resource measurements show the shell cannot meet approved requirements. No P01 acceptance can rely solely on EXP-001.
