# EXP-001 validation report

## Architecture preparation continuation

Change-level validation: BLOCKED. Independent R3/R4 review and requested active memory and interruption evidence remain missing. No phase or release approval is implied.

- **PASS - cancellation propagation:** native UI displayed `Stream started.` followed by `Cancelled`; the actual backend logged `EXP001_STREAM_CANCELLED`. This confirms cancellation reached the experimental generator for this case only.
- **PASS - limited native rejection:** calling `plugin:fs|read_text_file` without the filesystem plugin resulted in `Native operation rejected` in the native UI. This proves the attempted operation did not succeed; it does not distinguish an absent plugin from an ACL rejection or prove general native isolation.
- **PASS - process termination:** five launches of `measure_desktop.ps1` requested window closure and each process reported `exited=True` within five seconds.
- **PARTIAL - startup/idle memory:** five observations of process launch to nonzero window handle: 10949, 115, 123, 134, 127 ms; application process working sets after two seconds: 28483584, 28389376, 28352512, 28446720, 28409856 bytes. The first was a cold-ish observation, not a controlled cold boot. Window handle is not visual readiness; separate WebView2 subprocess memory is excluded. Active memory was not measured.
- **NOT_RUN - interruption while actively streaming:** an attempt resulted in UI `Timeout` before backend stop could be reliably established. Backend then became unavailable. This does not prove interruption behavior or recovery after a mid-stream failure.
- **PASS - installer generation:** current experimental source built successfully with `npm run tauri -- build --config tauri-bundle.json` using project-local caches and approved outside-sandbox execution. Installer size 1,906,131 bytes, SHA-256 `50602C40F89CACD6EC47C84D530C3CD238CAD0328E4165E7E4CAF79AB682F598`. Installer not installed, run, signed or tested.
- **PASS - regression:** `.venv\Scripts\python.exe -m unittest discover -s tests -v` produced 9 passing tests, exit 0. These are in-process backend tests, not live model tests.
- **BLOCKED - Local AI:** runtime, endpoint and model information await founder; no live model test executed.

## Final desktop continuation

Change validation verdict: BLOCKED; independent review and required native security/performance evidence remain missing. Earlier records below are preserved as historical observations.

| Requirement | Implemented | Verification and evidence | Architecture impact |
|---|---|---|---|
| Cancellation | Yes | PASS: native app displayed `Cancelled` after submitting the slow mock and pressing Cancel; server-side cancellation propagation was not verified. | Medium |
| Timeout | Yes, experimental 2 s | PASS: native slow mock displayed `Timeout`. | Medium |
| Provider error | Yes | PASS: native app displayed `Error: Backend error 502`; simulated 503 passes backend test but was not exercised in the desktop. | Medium |
| Connection recovery | Yes | PASS: stopping backend changed status from Connected to Unavailable; restarting it restored Connected. This was an idle interruption, not interruption during streaming. | Medium |
| Streaming interruption | Partial | NOT_RUN: no active stream was interrupted. | Medium |
| Native permission rejection | Not implemented as a probe | NOT_RUN: no custom commands or native plugins appear in configuration, but no actual rejection test was performed. | High |
| Shutdown | Yes | PARTIAL: clicking Close removed the window from the native window inventory; process exit was not independently checked. | Low |
| Startup / memory | Not measured | NOT_RUN: no repeated cold/warm startup or idle/active memory measurements. | Medium |
| Mock/structured backend tests | Yes | PASS: 9 tests, exit 0, 0.908 s. | Medium |
| Installer | Built for prior source revision | PASS for generation only: NSIS installer is 1,906,022 bytes at `.cargo-target/release/bundle/nsis/Genesis Experiment_0.1.0_x64-setup.exe`; generated before latest UI changes. Installation and signing are NOT_RUN. | Medium |
| Local inference | Not implemented | BLOCKED pending founder endpoint/model; no claim of local inference feasibility. | High |

The rebuilt desktop executable compiled successfully after the scenario controls were added. The historical installer does not include those changes and must not be treated as the current build. For a manual installer test, first obtain explicit authorization for the proposed installation scope, rebuild the installer from the chosen revision, verify the installer path and integrity, choose an isolated test account or VM and a known destination, run setup under that account, launch and exercise the backend path, and record uninstall and residual-file behavior. Do not bypass Windows security warnings.

## Targeted validation continuation

Preserving prior results below. Change-level result: BLOCKED because required desktop security/resilience evidence and independent review remain missing. This is not phase certification.

| Requirement | Status | New evidence and limitations |
|---|---|---|
| Mock provider error / unavailable | Verified at backend | Added synthetic 502 and 503 scenarios. `.venv\Scripts\python.exe -m unittest discover -s tests -v`: 9 tests passed in 0.909 s, exit 0. Desktop does not select these scenarios yet. |
| Timeout | Verified at HTTP client only | `tests/measure_http.py` observed httpx ReadTimeout at 0.3 seconds against the intentionally delayed endpoint. Desktop timeout path remains not tested. |
| Backend latency | Verified, limited sample | Five sequential loopback health requests using a persistent httpx client: 60.93, 17.94, 12.89, 3.24, 23.91 ms; median 17.94 ms. Includes client and scheduling effects. |
| Time to first chunk | Verified, limited sample | Same session, five loopback synthetic streams: 5.02, 2.69, 2.72, 2.21, 3.08 ms; median 2.72 ms. Not desktop rendering latency. |
| Request cancellation, interruption and recovery | Not tested | Existing desktop cancellation control exists; actual propagation and interrupted-stream UI behavior have not been verified. |
| Native security | Not tested | Configuration exposes no custom commands or added native plugins and restricts connect-src to loopback. Runtime rejection of unauthorized native calls has not been exercised. CORS/CSP do not authenticate local processes. |
| Graceful shutdown | Not tested | Prior close click was observed but process exit was not independently verified. |
| Startup and process memory | Not tested | No repeatable native process measurements were collected. |
| Live local inference | Blocked by external prerequisite | Founder is providing runtime endpoint and model information. |
| Installer | First attempt failed | `npm run tauri -- build --config tauri-bundle.json` built executable but NSIS extraction failed with access denied (os error 5). This was not an installer. |

An outside-sandbox retry with LOCALAPPDATA, CARGO_HOME and CARGO_TARGET_DIR redirected inside this experiment completed successfully (exit 0) and generated `.cargo-target/release/bundle/nsis/Genesis Experiment_0.1.0_x64-setup.exe`. Installer execution, installation, signing, installed-app behavior and uninstall were not tested. The sandboxed retry with redirected LOCALAPPDATA still failed during NSIS extraction with access denied.

The initial frontend implementation lacks scenario selection for the new mock failure cases; no desktop error handling is claimed verified. No production authentication or trusted local endpoint identity was added. Production must authenticate and bind actor, tenant and request context server-side, validate every model proposal, protect the loopback endpoint from local process impersonation, and apply least privilege independently of CORS/CSP.

## Continuation evidence

The native release executable was launched on Windows and its actual Tauri WebView displayed the experiment. With the backend stopped, it displayed Unavailable; after starting Uvicorn it displayed Connected. Submitting the default synthetic message displayed the initial mock chunk followed by the completed response. The invalid example displayed Rejected (HTTP 422), corroborated by the backend log. The window close button was invoked; graceful process shutdown was not independently verified. This is native execution evidence, not a browser preview or installer test.

Cancellation, interruption during a request, timeout, unauthorized native operation, provider failure simulation, repeated performance measurements and installer behavior remain NOT_RUN. Real local inference remains BLOCKED: the current process and listening port checks found no matching runtime or known endpoint. No model inventory or documented API was established. The user should open their existing Ollama or Llama application and provide its local API endpoint and an available model name; no installation or model download should be inferred from this request.

Overall experimental validation: BLOCKED. This is not a phase or release validation. The independent technical review required for any R3/R4 readiness claim has not been performed. No production security claim is made.

## Checks actually performed

| Check | Result | Evidence / limitation |
|---|---|---|
| Frontend compilation | PASS | `npm run tauri -- build --no-bundle` invoked `npm run build`; TypeScript and Vite completed. This is not a desktop test. |
| Windows native executable build | PASS | After correcting a missing icon, `npm run tauri -- build --no-bundle` exited 0. The release executable is 8,460,288 bytes. It was not launched or packaged as an installer. |
| Backend deterministic tests | PASS | `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`: 7 tests, 0 failures, 0 errors, 0.880s. Includes unsupported component, extra fields, malformed JSON, unknown provider and ordered mock response. TestClient is in-process. |
| Actual loopback streaming | PASS | `.\.venv\Scripts\python.exe tests\observe_stream.py`: HTTP 200, four ordered chunks at 329.8, 535.8, 742.2 and 948.1 ms from client start, one run. Intentional 200 ms delays; includes HTTP client initialization. |
| Health endpoint | PASS | One HTTP GET with urllib returned 200 in 71.38 ms including client startup; not a performance benchmark. |
| Local model inference | BLOCKED | No available documented endpoint and model established. No model downloaded. |
| Cloud provider | BLOCKED | Only a fixed mock response exists; provider errors and unavailability have not been implemented and live cloud behavior is deliberately outside scope. |
| Desktop integration, cancellation and interruption | BLOCKED | Actual desktop-to-backend interaction, cancellation propagation, timeout, native permissions, reconnect and interruption have not been verified. |
| Native packaging and resource measures | BLOCKED | The executable was built but not launched; no installer, startup time or idle memory evidence. The executable size is not an installed application size. |
| Unauthorized native operations | BLOCKED | No shell/filesystem plugin is intentionally configured, but negative invocation and production threat model have not been verified. |

One attempted ad-hoc stream measurement failed due to shell quoting with a Python SyntaxError; the subsequent standalone `tests/observe_stream.py` succeeded. No result was hidden or treated as a pass.

The first native build failed with a missing `src-tauri/icons/icon.ico`. Running `python create_icon.py` created a minimal test icon; the subsequent identical build passed. The build emitted a `STATIC_VCRUNTIME` deprecation warning. This is experiment-only and requires review before any production decision.

Risk: the app talks to unauthenticated loopback HTTP. Origin restrictions and CSP do not authenticate local processes. This is a synthetic test boundary only, and production identity, local endpoint trust and tenant isolation were not tested. No isolated independent human review has been performed.
