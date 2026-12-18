# EXP-001 Genesis

Experimental source only. Not a production application and not authorized for customer data.

From this directory in PowerShell, install the project-scoped dependencies if needed:

```powershell
python -m venv .venv
$env:PIP_CACHE_DIR = "$PWD\.pip-cache"
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:npm_config_cache = "$PWD\.npm-cache"
npm ci --no-audit --no-fund
```

Start the synthetic backend in one terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend:app --host 127.0.0.1 --port 8765
```

Run tests: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Compile the frontend: `npm run build`. To attempt a native build, set `$env:CARGO_HOME = "$PWD\.cargo"` and `$env:CARGO_TARGET_DIR = "$PWD\.cargo-target"`, then run `npm run tauri -- build --no-bundle`. The native build and GUI must be verified separately; see VALIDATION_REPORT.md. Never expose the test backend to a network or use sensitive information.
