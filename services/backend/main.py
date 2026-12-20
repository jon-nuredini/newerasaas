import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from s04.observability import install_observability

if any(name.startswith("S02_TEST_AUTH_") for name in os.environ) or os.getenv("S02_AUTH_MODE"):
    raise RuntimeError("Test authentication configuration is prohibited in production")

app = FastAPI(title="Foundation service")
install_observability(app)
app.add_middleware(CORSMiddleware, allow_origins=["http://tauri.localhost", "tauri://localhost", "http://localhost:1420"], allow_methods=["GET"], allow_headers=[])

@app.get("/health")
def health():
    return {"status": "ok"}
