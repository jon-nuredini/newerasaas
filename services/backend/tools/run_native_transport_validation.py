"""Run a focused native transport check against the S04 synthetic PostgreSQL demo."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import psycopg
from psycopg.conninfo import make_conninfo

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = BACKEND_ROOT.parents[1]
SECRET_DIRECTORY = Path(os.environ["LOCALAPPDATA"]) / "NewEraSaaS" / "S04"
TAURI_ROOT = REPOSITORY_ROOT / "apps" / "desktop" / "src-tauri"
sys.path.insert(0, str(BACKEND_ROOT / "tools"))

from s04_dev_supervisor import backend_config, start_backend, stop_process  # noqa: E402


def read_secret(name):
    value = (SECRET_DIRECTORY / name).read_text(encoding="utf-8").strip()
    if len(value) < 32:
        raise RuntimeError("S04 credential file failed its length check")
    return value


def admin_dsn():
    return make_conninfo(
        host="127.0.0.1",
        port=5434,
        dbname="s02_dev",
        user="s04_admin",
        password=read_secret("postgres-password.txt"),
    )


def record_snapshot(dsn):
    with psycopg.connect(dsn) as connection:
        version = int(connection.execute("SHOW server_version_num").fetchone()[0])
        if version != 170012:
            raise RuntimeError("Native transport validation requires PostgreSQL 17.12")
        return connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records "
            "WHERE organization_id IN (%s, %s) ORDER BY id",
            (
                "00000000-0000-0000-0000-000000004201",
                "00000000-0000-0000-0000-000000004202",
            ),
        ).fetchall()


def run():
    with socket.socket() as listener_check:
        if listener_check.connect_ex(("127.0.0.1", 8766)) == 0:
            raise RuntimeError("Port 8766 is already in use; refusing to replace the live backend")

    dsn = admin_dsn()
    before = record_snapshot(dsn)
    expected = {
        ("00000000-0000-0000-0000-000000004301", "00000000-0000-0000-0000-000000004201"),
        ("00000000-0000-0000-0000-000000004302", "00000000-0000-0000-0000-000000004202"),
    }
    if not expected.issubset({(str(row[0]), str(row[1])) for row in before}):
        raise RuntimeError("The fixed synthetic tenant records are not provisioned")

    config, native_environment = backend_config()
    backend = None
    try:
        backend_started = time.perf_counter()
        backend = start_backend(Path(sys.executable), config)
        backend_ready_seconds = time.perf_counter() - backend_started
        environment = os.environ.copy()
        environment["S04_BACKEND_CERT_PEM"] = native_environment["S04_BACKEND_CERT_PEM"]
        environment["S04_DEV_BOOTSTRAP_SECRET"] = native_environment["S04_DEV_BOOTSTRAP_SECRET"]
        result = subprocess.run(
            [
                "cargo",
                "test",
                "--locked",
                "live_native_transport_denies_foreign_record_without_disclosure",
                "--",
                "--ignored",
                "--nocapture",
            ],
            cwd=TAURI_ROOT,
            env=environment,
            check=False,
            timeout=180,
        )
    finally:
        stop_process(backend)
        config.clear()
        native_environment.pop("S04_BACKEND_CERT_PEM", None)
        native_environment.pop("S04_DEV_BOOTSTRAP_SECRET", None)

    after = record_snapshot(dsn)
    if after != before:
        raise RuntimeError("Read and denial validation changed persisted synthetic records")
    if result.returncode != 0:
        return result.returncode
    print(f"Observed S04 backend process-to-ready: {backend_ready_seconds:.3f} seconds (n=1)")
    print("PASS: typed native transport authorized the tenant read, denied the foreign ID, returned a valid correlation ID, and preserved PostgreSQL state.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(run())
    except subprocess.TimeoutExpired:
        raise SystemExit("FAIL: native transport integration test timed out")
