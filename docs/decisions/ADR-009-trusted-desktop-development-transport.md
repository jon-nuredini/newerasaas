# ADR-009 | Trusted desktop development transport

**Status:** Approved for the founder-authorized P01-S04 development scope
**Date:** 2026-12-19
**Owner and approval reference:** Founder directive, `P01 FOUNDATION / S04 TRUSTED DESKTOP TRANSPORT - BLOCKER RESOLUTION`
**Related decision / phase / requirements:** ADR-006; S02 credential-transport gate; P01-S04 workspace, audit, redaction and recovery criteria; GOV-001

## Context

The S04 desktop needs to exercise the existing protected organization-context, record-read and record-create operations against the isolated PostgreSQL security foundation. ADR-006 requires authenticated HTTPS and the S02 security design prohibits sending bearer credentials to an unauthenticated loopback endpoint. CORS, CSP and the loopback address do not establish backend identity.

The desktop currently uses Tauri 2, React, FastAPI, Uvicorn and PostgreSQL 17.12. The existing Python test identity and protected routes are isolated in `services/backend/s02_test_auth`; the production source archive intentionally excludes them. React must not receive a bearer token, signing key, bootstrap secret, database credential, or authority to choose a network destination or authorization header.

## Options and evidence

| Option | Assessment |
|---|---|
| Loopback HTTPS with a per-run pinned certificate | Selected. HTTPS protects credential bytes in transit; a short-lived development CA certificate is provided to the native client through the trusted local development launcher, not learned from the listener. The backend presents a separate IP-scoped server leaf signed by that CA. Rust validates the chain and the IP subject name before any credential-bearing request. Uvicorn and Python `ssl.SSLContext` support TLS server configuration. |
| Windows named pipe | Rejected for this slice. Windows supports ACL-protected pipes and server-process-ID inspection, but the current FastAPI/Uvicorn HTTP stack has no approved named-pipe listener in this repository. A custom protocol adapter would add Windows-specific transport code and would not provide the future HTTPS/cloud path in ADR-006. |
| Native local-process IPC as the application transport | Rejected as the desktop-to-backend transport. It would require a new cross-process protocol and lifecycle supervisor in place of the current HTTP API. Tauri IPC remains the narrow React-to-Rust boundary; Rust then uses the existing versioned HTTPS API. |
| HTTPS with system or public CA trust | Rejected for the isolated local demonstration. It requires persistent certificate issuance/installation and trust lifecycle beyond this scope. |

The native side uses `reqwest` with only the current per-run CA certificate as its trusted root, hostname verification enabled, a fixed `https://127.0.0.1` origin, bounded timeouts and redirects disabled. The TLS server certificate is a separate non-CA leaf with the `127.0.0.1` IP subject alternative name and server-auth purpose. Tauri custom commands carry typed application operations; no generic HTTP proxy or arbitrary destination is exposed. Relevant implementation references: [Tauri commands](https://v2.tauri.app/develop/calling-rust/), [Tauri capabilities](https://v2.tauri.app/security/capabilities/), [reqwest TLS root certificates](https://docs.rs/reqwest/latest/reqwest/struct.ClientBuilder.html), [Uvicorn HTTPS settings](https://uvicorn.dev/settings/) and [Python SSLContext](https://docs.python.org/3/library/ssl.html#ssl.SSLContext.load_cert_chain).

## Decision and rationale

For the authorized isolated development composition, a local supervisor starts the development-only FastAPI composition and the Tauri app. It creates an ephemeral CA key and certificate, a separately keyed short-lived server leaf certificate, a bootstrap secret and a test signing key in memory. The CA private key is not sent to the backend or native app and is not persisted. The supervisor passes only the server leaf/key, database application DSN and bootstrap material to the backend through an inherited standard-input pipe. The backend binds only to `127.0.0.1`. It loads the leaf private key into an `SSLContext` from short-lived files under the protected S04 secret directory and removes the files before accepting requests. The supervisor provides only the public CA certificate and bootstrap secret to the native app process through non-`VITE_` environment variables; no credential is written to source, command arguments, frontend assets, logs or persistent application preferences.

The native Rust layer trusts only that per-run CA, validates the leaf chain and IP subject name, and establishes TLS before it sends the bootstrap secret or a bearer token. A fixed native endpoint and operation-specific Tauri commands prevent the frontend from selecting a host, path template, authorization header, actor, role or entitlement. Native commands accept only validated organization selectors and record fields. Rust keeps the short-lived bearer session in memory and builds the authorization header itself. The backend issues a session only after a constant-time bootstrap-secret check, for one fixed synthetic actor, with the existing maximum 600-second token lifetime. The backend resolves actor, organization, membership, role and entitlement on each operation using the existing S02/S03 code and restricted PostgreSQL application role.

The development composition is opt-in and fails closed when its isolated configuration, current certificate pin or bootstrap secret is absent. Development-only commands and backend routes are compiled or packaged out of production artifacts. Production protected routes remain disabled pending a separately approved production identity adapter and transport lifecycle.

## Threat model and trust assumptions

This boundary addresses a local process occupying or impersonating the expected TCP endpoint, invalid or expired TLS identity, malformed or unauthorized native IPC input, accidental frontend credential exposure, and unsafe credential logging or persistence. The app does not send bootstrap or bearer credentials until TLS verification of the launcher-provided certificate succeeds.

The trusted boundary includes the founder-authorized local launcher, the checked-out development source, the current user account, Windows or other supported operating system, the Tauri native process, the development backend process, Docker Desktop, and the isolated synthetic database. The design does not protect against a fully compromised operating system, a privileged administrator, a compromised trusted launcher or backend, debugger/process-memory inspection by an equally privileged local user, or deliberate modification of the trusted development source. Bearer replay remains possible inside its 600-second lifetime if the native process or backend is compromised. Membership changes affect the next request after commit; in-flight work retains the existing S02/S03 contract.

## Consequences and validation

- Preserve the S02 production-exclusion and server-authoritative identity, authorization, entitlement, RLS, privilege and pool contracts without change.
- Keep development TLS private key, session signing key, bootstrap secret, bearer token and database credentials out of React and persistent application preferences. Delete temporary TLS files as soon as the server SSL context loads; clear transient state and terminate child processes on orderly shutdown.
- Use actual PostgreSQL 17.12 with the restricted application role. Keep the workspace demonstration database isolated from the existing S02 regression cluster because PostgreSQL roles are cluster-wide and the existing suite deliberately rejects pre-existing S02 roles.
- Required evidence includes a valid pinned CA-to-server-leaf HTTPS session and protected operations; rejection of an impostor certificate before an HTTP credential-bearing request; malformed IPC and arbitrary destination/header rejection; credential redaction; 600-second session expiry; tenant and entitlement denials with unchanged persisted state; backend interruption/restart; production source and native artifact exclusion; and all existing S01-S03 tests.
- The development backend is a local synthetic composition, not production authentication. The public certificate pin is valid only for the launcher process that supplies it. The frontend environment is not a secret boundary; the launcher therefore uses non-`VITE_` names, and bundle scans remain mandatory.
- Reconsider this decision before adding another native operation, changing the trusted origin, exposing the test issuer outside the local composition, switching to cloud services, or implementing production authentication. Future hosted endpoints require production certificate validation, a separately approved identity/session lifecycle, secure credential storage, update/signing policy and cross-platform transport tests.

## Revision history

- 2026-12-19: Founder authorized this focused development-only decision and implementation. Design and runtime validation remain subject to the S04 R4 review and acceptance requirements; this ADR does not accept S04 or P01.
- 2026-12-20: Live Rustls validation showed that using a CA certificate as the HTTPS server leaf fails with `CaUsedAsEndEntity`. The implementation now pins an ephemeral CA and serves a separately signed IP-scoped leaf. Python certificate-structure and native pinned-chain positive/negative tests pass. This corrects certificate profile details without changing the approved transport direction; independent S04 review remains pending.
