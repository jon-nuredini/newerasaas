# P01-S01 change validation

## Reproducibility and CI continuation

Independent local build and connectivity update: `npm ci --no-audit --no-fund`, `npm run build`, and `npm run tauri -- build --no-bundle -- --locked` succeeded using workspace-local `.cargo` and `apps/desktop/src-tauri/target`, not EXP-001. The actual independent executable displayed Connected against the service running from the project's own `.venv`; stopping the service produced Service unavailable and restarting it eventually restored Connected. The native window closed; process termination and launch while already unavailable were not independently verified. Recovery timing was not measured. The GitHub connector and authenticated CLI verified the specified repository is private and belongs to `jon-nuredini`; `git ls-remote` found an existing main commit, which must be preserved. CI remains NOT_RUN until an actual run.

- P00 assessment's current PASS and earlier historical BLOCKED status have been separated; the sequencing error remains recorded.
- The backend project virtual environment ran `.venv\Scripts\python.exe -m pytest -q`: one pass, one Starlette/anyio deprecation warning. `pip check` found no broken requirements. The warning remains unresolved.
- `npm ci --no-audit --no-fund` and `npm run build` succeeded. The independent native build uses a workspace-local Cargo home and application-local target rather than EXP-001; consult subsequent result when available.
- Workflow now requests read-only repository contents and includes a native Windows build with Cargo lock enforcement. It has not run in GitHub Actions.
- An initial limited secret-pattern scan inspected 97 untracked, unignored files for four common credential formats and found no matches or files above 1 MB. This is not a complete secret or personal-data audit and no staged inventory has been reviewed. Ignore checks confirmed exclusions for node_modules, .venv and the experimental target. No commit or upload is authorized until private destination and history are verified and the staged inventory is audited.
- Historical initial sandbox attempt: GitHub CLI returned HTTP 401. Subsequent authenticated verification outside the sandbox established private repository ownership and an existing remote main commit. No push, CI run or clean checkout has yet been demonstrated.

**Verdict: BLOCKED.** Scope: initial Windows desktop and local health service. No commits exist; changes are untracked. CI, clean-checkout reproducibility, negative desktop recovery and independent review remain unverified. This is not a phase verdict.

| Check | Result | Evidence |
|---|---|---|
| Frontend compile | PASS | `npm run build` in apps/desktop exited 0; TypeScript and Vite succeeded. |
| Backend health test | PASS | `.venv\Scripts\python.exe -m pytest -q` in services/backend: 1 passed, 1 deprecation warning, exit 0. |
| Native release build | PASS | `npm run tauri -- build --no-bundle` exited 0 using the EXP-001 Cargo cache and target; clean build not demonstrated. |
| Native desktop/backend | PASS | Actual Windows Foundation window displayed `Backend: Connected` while local Uvicorn served `/health` with HTTP 200. Backend used the pre-existing EXP-001 virtual environment for this interactive run. |
| Desktop unavailable/recovery | NOT_RUN | Implemented polling and safe message not yet exercised on the production shell. |
| CI | BLOCKED | GitHub Actions workflow exists, but no remote, commit, push or run exists; external destination and separate authorization are needed. |
| Clean setup and independent review | BLOCKED | No clean-checkout reproduction or independent R4 review performed. |

Security: local loopback health is unauthenticated and only returns a fixed status; it does not establish server identity, tenant isolation, authorization or production readiness. No unrestricted native commands were configured. The copied EXP-001 icon is a placeholder and not final branding. EXP-001 artifacts were used for native cache and output, not as production application code.

P00 sequencing: S01 scaffolding began before the P00 verdict was recorded; the issue and subsequent assessment are preserved in `harness/P00_READINESS_REPORT.md`. No S02 work was performed.
