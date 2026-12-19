# P01-S01 independent technical review package

## Review target

Source commit `1ee71f19eef9ab45a9802812e69cc2630910ccc4` on main. This is a preparation package from the implementer, not an independent review or approval. Review the source at that commit. The current validation report and this package are subsequent documentation changes.

## Boundaries

- `apps/desktop` contains the React health indicator and Tauri native shell. The UI polls the fixed loopback health URL, validates the response and displays a safe unavailable state. The Rust entry point only starts Tauri.
- `services/backend` is a separate FastAPI process exposing the fixed health response. The developer starts it separately. No identity, tenant, database, entitlement or business operations exist in S01.
- Native IPC has no custom command handler, plugin or capability file. Tauri configuration specifies a restrictive production CSP with connection access to `http://127.0.0.1:8765`. Generated ACL schemas describe available permissions, not permissions granted to the app. No unauthorized native invocation was dynamically tested in S01.
- CORS allows named development/Tauri origins and GET. CORS and CSP do not authenticate the service or client. Another local process may impersonate the health endpoint. Do not add sensitive operations to this unauthenticated boundary. Review trusted service identity, session verification and server-side authorization before protected operations.
- CI runs on a Windows hosted runner with repository contents read permission, no deployment or configured secrets. Actions use version tags and `windows-latest`, which can move. Pin immutable action revisions and consider a fixed runner image in a later hardening change. Checkout persists its read-only credential by default until cleanup.

## Source inventory

Desktop application and tooling

- `apps/desktop/index.html`
- `apps/desktop/src/main.tsx`
- `apps/desktop/tsconfig.json`
- `apps/desktop/package.json`
- `apps/desktop/package-lock.json`
- `apps/desktop/rust-toolchain.toml`
- `apps/desktop/src-tauri/Cargo.toml`
- `apps/desktop/src-tauri/Cargo.lock`
- `apps/desktop/src-tauri/build.rs`
- `apps/desktop/src-tauri/src/main.rs`
- `apps/desktop/src-tauri/tauri.conf.json`
- `apps/desktop/src-tauri/icons/icon.ico` - placeholder icon
- `apps/desktop/src-tauri/gen/schemas/acl-manifests.json`
- `apps/desktop/src-tauri/gen/schemas/capabilities.json`
- `apps/desktop/src-tauri/gen/schemas/desktop-schema.json`
- `apps/desktop/src-tauri/gen/schemas/windows-schema.json` - generated schema files

Backend, automation and records

- `services/backend/main.py`
- `services/backend/test_health.py`
- `services/backend/requirements.txt`
- `services/backend/requirements.lock`
- `.github/workflows/foundation.yml`
- `.gitignore`
- `docs/roadmap/P01_FOUNDATION_SPEC_DRAFT.md`
- `docs/quality/QUALITY_STRATEGY.md`
- `docs/decisions/DECISION_REGISTER.md` and ADR-001 through ADR-008 in `docs/decisions/`
- `harness/S01_VALIDATION_REPORT.md`, `harness/BUILD_STATUS.md`, `harness/FOUNDER_APPROVALS.md`

## Dependency and security evidence

Node 24.13.1 and Python 3.13.12 are selected in CI, Rust 1.93.1 in the toolchain file. npm and Cargo locks and the Python requirements lock are committed. The local Python environment passed `pip check`. The backend test passed with a Starlette/anyio deprecation warning. CI also reported Node 20 action deprecation and forced Node 24 execution. Review updates separately from functionality.

The initial staged inventory contained 98 paths. A limited scan of staged contents for common GitHub, OpenAI, AWS and private-key patterns found no matches; no staged file exceeded 1 MB. Ignore rules exclude environment files, virtual environments, dependencies, build outputs, common keys and model files. Pattern scanning cannot rule out arbitrary secrets or personal data. No complete dependency vulnerability assessment is established by lockfiles or this scan.

## Reproduction evidence

[Foundation checks](https://github.com/jon-nuredini/newerasaas/actions/runs/50389421704) completed successfully on the source commit. The single Windows job installed dependencies, compiled TypeScript/Vite and the locked native application, and passed one backend test. The clean local checkout built independently of EXP-001, launched its own backend and showed Connected in the native shell. Separate local observations covered unavailable service, shutdown and recovery. See `harness/S01_VALIDATION_REPORT.md` for limitations and commands.

## Review assignment and acceptance

For R3/R4 changes and P01 phase readiness, a qualified reviewer distinct from the implementer must inspect the actual code, configuration, lockfiles, tests, threat boundaries and evidence. Review loopback impersonation, native permissions, unsafe rendering, dependency and CI risks, failure recovery and whether the evidence matches the tested revision. Record findings, severity, disposition and reviewer identity. The founder or delegated human must approve R3/R4 readiness after review. This package records no independent review. The founder conditionally approved S01 for a justified risk below R3; the scoped R2 assessment and acceptance are recorded in S01_VALIDATION_REPORT.md.

S01 covers the scaffold portion of P01-AC01 and applicable desktop error behavior in P01-AC04. Actual CI and clean Windows reproduction support S01. Full AC01 includes later synthetic fixtures. AC02 and AC03, audit correlation/redaction in AC04, and phase-wide R4 tests remain for later authorized slices. S01 acceptance cannot establish full P01 acceptance. Before S02 implementation, obtain founder and independent reviewer approval of the test identity, tenant enforcement and database role design, plus separate founder authorization. Retain independent R4 review and human approval for P01 phase exit.
