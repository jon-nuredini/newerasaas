from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Foundation service")
app.add_middleware(CORSMiddleware, allow_origins=["http://tauri.localhost", "tauri://localhost", "http://localhost:1420"], allow_methods=["GET"], allow_headers=[])

@app.get("/health")
def health():
    return {"status": "ok"}
