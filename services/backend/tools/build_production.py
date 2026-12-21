"""Build the production source archive from an explicit allowlist."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "main.py",
    "s02/__init__.py",
    "s02/api.py",
    "s02/authorization.py",
    "s02/database.py",
    "s04/__init__.py",
    "s04/observability.py",
    "intelligence/__init__.py",
    "intelligence/contracts.py",
    "intelligence/protocols.py",
    "intelligence/observability.py",
    "intelligence/stream_validation.py",
    "intelligence/tools.py",
    "intelligence/business_tools.py",
    "intelligence/orchestrator.py",
)
ENTRY = """from main import app
import os
import uvicorn
uvicorn.run(app, host='127.0.0.1', port=int(os.environ.get('S02_PORT', '8765')))
"""


def build(destination):
    with ZipFile(destination, "w", compression=ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(ROOT / name, name)
        archive.writestr("__main__.py", ENTRY)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
