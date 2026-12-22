"""S02-07: inspect and start the actual production source archive."""
import os
import secrets
import socket
import subprocess
import sys
import time
from zipfile import ZipFile
from uuid import UUID

import httpx

from tools.build_production import FILES, build
from s02_test_auth.identity import TestIdentity


def test_s02_07_production_exclusion(tmp_path):
    artifact = tmp_path / "production.pyz"
    build(artifact)
    with ZipFile(artifact) as archive:
        assert set(archive.namelist()) == set(FILES) | {"__main__.py"}
        assert not any("s02_test_auth" in name for name in archive.namelist())
        assert not any(name.startswith("s04/dev_") for name in archive.namelist())
        assert "intelligence/openai_responses.py" not in archive.namelist()
        assert {
            "intelligence/contracts.py",
            "intelligence/protocols.py",
            "intelligence/observability.py",
            "intelligence/stream_validation.py",
            "intelligence/tools.py",
            "intelligence/business_tools.py",
            "intelligence/orchestrator.py",
        }.issubset(set(archive.namelist()))
        assert "intelligence/evaluation.py" not in archive.namelist()
        assert not any("tests/fakes/intelligence_provider" in name for name in archive.namelist())
        assert not any("evaluations/s02_scenarios" in name for name in archive.namelist())
        assert all(b"import jwt" not in archive.read(name) for name in archive.namelist())
        artifact_source = b"\n".join(archive.read(name) for name in archive.namelist())
        assert b"/__development/session" not in artifact_source
        assert b"S04_DEV_BOOTSTRAP_SECRET" not in artifact_source
    env = {k: v for k, v in os.environ.items() if not k.startswith("S02_")}
    unsafe = subprocess.run([sys.executable, "-I", str(artifact)],
                            env=env | {"S02_TEST_AUTH_KEY": "test-config"},
                            capture_output=True, timeout=10)
    assert unsafe.returncode != 0
    assert b"prohibited in production" in unsafe.stderr
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen([sys.executable, "-I", str(artifact)],
                               env=env | {"S02_PORT": str(port)},
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=1, trust_env=False) as client:
            for _ in range(100):
                if process.poll() is not None:
                    raise AssertionError("Production artifact exited")
                try:
                    if client.get("/health").status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(.1)
            else:
                raise AssertionError("Production artifact failed to start")
            token = TestIdentity(secrets.token_bytes(32)).issue(UUID(int=101))
            assert client.get("/v1/organizations/00000000-0000-0000-0000-0000000000c9/context",
                              headers={"Authorization": "Bearer " + token}).status_code == 404
            assert client.post(
                "/v1/organizations/00000000-0000-0000-0000-0000000000c9/intelligence/conversation",
                json={"user_message": "must not enter the production foundation"},
                headers={"Authorization": "Bearer " + token},
            ).status_code == 404
    finally:
        process.terminate()
        process.wait(timeout=10)
