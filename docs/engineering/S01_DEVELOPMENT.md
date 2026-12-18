# S01 local development

Windows development baseline: Node 24.13.1, Python 3.13.12, Rust/Cargo 1.93.1, Visual C++ build tools and WebView2 were present on the development machine. This is not a supported OS matrix.

In `services/backend`, create `.venv` with `python -m venv .venv`, then run `.\.venv\Scripts\python.exe -m pip install -r requirements.lock`. Run `.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8765` in a terminal. For the backend test run `.\.venv\Scripts\python.exe -m pytest -q`.

In `apps/desktop`, run `npm ci`, then `npm run tauri -- dev`. The native shell polls the synthetic local health endpoint. `npm run build` verifies the TypeScript/Vite build. The local health service is unauthenticated and must not carry customer data or be exposed publicly.

The GitHub Actions workflow is present but has not run. For an independent local native build set `$env:CARGO_HOME = 'C:\New era of SaaS\.cargo'` and run `npm run tauri -- build --no-bundle -- --locked` from `apps/desktop`; output uses the application's own `src-tauri/target`. The first build downloads Rust crates and can take time. A clean checkout and actual CI run remain unverified. No production identity, tenant isolation, AI, database, billing or deployment is implemented.
