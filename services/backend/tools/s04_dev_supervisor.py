"""Run the isolated synthetic HTTPS backend and Tauri HMR app as one dev session."""
import json
import os
from pathlib import Path
import secrets
import signal
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
import ipaddress

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from psycopg.conninfo import make_conninfo
from sqlalchemy import URL

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = BACKEND_ROOT.parent.parent
DESKTOP_ROOT = REPOSITORY_ROOT / "apps" / "desktop"
SECRET_DIRECTORY = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "NewEraSaaS" / "S04"
DEV_SERVER = BACKEND_ROOT / "tools" / "s04_dev_server.py"
APP_HOST = "127.0.0.1"
APP_PORT = 5434
APP_DATABASE = "s02_dev"


def read_secret(name):
    value = (SECRET_DIRECTORY / name).read_text(encoding="utf-8").strip()
    if len(value) < 32:
        raise RuntimeError(f"S04 credential file is invalid: {name}")
    return value


def application_dsn():
    return URL.create(
        "postgresql+psycopg", username="s02_app", password=read_secret("application-password.txt"),
        host=APP_HOST, port=APP_PORT, database=APP_DATABASE,
    ).render_as_string(hide_password=False)


def create_tls_certificate():
    root_key = ec.generate_private_key(ec.SECP256R1())
    root_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "s04-local-development-root")])
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    root = (
        x509.CertificateBuilder()
        .subject_name(root_name)
        .issuer_name(root_name)
        .public_key(root_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=8))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=False, content_commitment=False, key_encipherment=False,
                data_encipherment=False, key_agreement=False, key_cert_sign=True,
                crl_sign=True, encipher_only=None, decipher_only=None,
            ),
            critical=True,
        )
        .sign(root_key, hashes.SHA256())
    )

    leaf_key = ec.generate_private_key(ec.SECP256R1())
    leaf_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "s04-local-backend")])
    leaf = (
        x509.CertificateBuilder()
        .subject_name(leaf_name)
        .issuer_name(root.subject)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=8))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, content_commitment=False, key_encipherment=False,
                data_encipherment=False, key_agreement=False, key_cert_sign=False,
                crl_sign=False, encipher_only=None, decipher_only=None,
            ),
            critical=True,
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(APP_HOST))]),
                       critical=False)
        .sign(root_key, hashes.SHA256())
    )
    trust_pem = root.public_bytes(serialization.Encoding.PEM).decode("ascii")
    certificate_pem = leaf.public_bytes(serialization.Encoding.PEM).decode("ascii")
    key_pem = leaf_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("ascii")
    return trust_pem, certificate_pem, key_pem


def tauri_process_environment(source=None):
    source = os.environ if source is None else source
    environment = {
        key: value for key, value in source.items()
        if not key.startswith(("S04_", "S02_TEST_AUTH_")) and key != "S02_AUTH_MODE"
    }
    for name in (
        "OPENAI_API_KEY", "S03_OPENAI_MODEL", "S03_CLOUD_EXECUTION_ENABLED",
        "S03_DETERMINISTIC_PROVIDER", "S03_EVALUATION_SCENARIO_IDS",
        "S03_MOCK_OPENAI_RESPONSES",
    ):
        environment.pop(name, None)
    return environment


def backend_process_environment(source=None):
    source = os.environ if source is None else source
    environment = {
        key: value for key, value in source.items()
        if not key.startswith(("S04_", "S02_TEST_AUTH_")) and key != "S02_AUTH_MODE"
    }
    # The credential is loaded by the trusted backend from user-scoped DPAPI storage.
    environment.pop("OPENAI_API_KEY", None)
    if environment.get("S03_DETERMINISTIC_PROVIDER") == "1":
        environment.pop("S03_OPENAI_MODEL", None)
        environment.pop("S03_CLOUD_EXECUTION_ENABLED", None)
        return environment
    environment.pop("S03_DETERMINISTIC_PROVIDER", None)
    if environment.get("S03_CLOUD_EXECUTION_ENABLED") != "1" or not environment.get("S03_OPENAI_MODEL"):
        for name in ("S03_OPENAI_MODEL", "S03_CLOUD_EXECUTION_ENABLED"):
            environment.pop(name, None)
    return environment


def backend_config():
    trust_pem, cert_pem, key_pem = create_tls_certificate()
    bootstrap_secret = secrets.token_urlsafe(48)
    signing_key = secrets.token_hex(32)
    config = {
        "bootstrap_secret": bootstrap_secret,
        "signing_key_hex": signing_key,
        "database_dsn": application_dsn(),
        "certificate_pem": cert_pem,
        "private_key_pem": key_pem,
    }
    env = tauri_process_environment()
    env["S04_BACKEND_CERT_PEM"] = trust_pem
    env["S04_DEV_BOOTSTRAP_SECRET"] = bootstrap_secret
    return config, env


def start_backend(python, config):
    environment = backend_process_environment()
    environment["PYTHONPATH"] = str(BACKEND_ROOT) + os.pathsep + environment.get("PYTHONPATH", "")
    environment["S03_EXECUTION_EVIDENCE_ENABLED"] = "1"
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=BACKEND_ROOT,
            capture_output=True, text=True, check=True, timeout=5,
        ).stdout.strip()
        if len(revision) == 40 and all(char in "0123456789abcdef" for char in revision):
            environment["S03_SOURCE_REVISION"] = revision
            dirty = bool(subprocess.run(
                ["git", "status", "--porcelain"], cwd=BACKEND_ROOT,
                capture_output=True, text=True, check=True, timeout=5,
            ).stdout.strip())
            environment["S03_SOURCE_DIRTY"] = "1" if dirty else "0"
    except (OSError, subprocess.SubprocessError):
        environment.pop("S03_SOURCE_REVISION", None)
        environment.pop("S03_SOURCE_DIRTY", None)
    process = subprocess.Popen(
        [str(python), str(DEV_SERVER)],
        cwd=BACKEND_ROOT,
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=None,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        text=True,
        encoding="utf-8",
        bufsize=1,
    )
    try:
        process.stdin.write(json.dumps(config, separators=(",", ":")) + "\n")
        process.stdin.close()
        result = []
        reader = threading.Thread(target=lambda: result.append(process.stdout.readline()), daemon=True)
        reader.start()
        reader.join(timeout=20)
        if reader.is_alive() or not result or result[0].strip() != "S04_SERVER_READY":
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            raise RuntimeError("S04 HTTPS backend did not become healthy within 20 seconds")
        return process
    except BaseException:
        if process.poll() is None:
            process.terminate()
        raise


def stop_process(process):
    if process is None or process.poll() is not None:
        return
    try:
        if os.name == "nt":
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            process.terminate()
    except OSError:
        process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def run():
    if os.name != "nt":
        raise RuntimeError("The live S04 Tauri development workflow is currently Windows-only")
    python = Path(sys.executable)
    node = shutil.which("node")
    tauri_cli = DESKTOP_ROOT / "node_modules" / "@tauri-apps" / "cli" / "tauri.js"
    if not python.exists() or not node or not tauri_cli.is_file():
        raise RuntimeError("Locked Python and installed desktop development dependencies are required")

    config, tauri_environment = backend_config()
    tauri_environment["S04_DEV_BOOTSTRAP_SECRET"] = config["bootstrap_secret"]
    backend = None
    tauri = None
    restarts = 0
    try:
        backend = start_backend(python, config)
        print("S04 HTTPS backend is ready with a per-run certificate pin.", flush=True)
        tauri = subprocess.Popen(
            [node, str(tauri_cli), "dev"],
            cwd=DESKTOP_ROOT,
            env=tauri_environment,
            stdin=None,
            stdout=None,
            stderr=None,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        while tauri.poll() is None:
            if backend.poll() is not None:
                if restarts >= 3:
                    raise RuntimeError("S04 backend exhausted its bounded restart attempts")
                restarts += 1
                delay = min(2 ** (restarts - 1), 4)
                print(f"S04 backend stopped; retrying once in {delay} seconds.", flush=True)
                time.sleep(delay)
                backend = start_backend(python, config)
                print("S04 HTTPS backend recovered with the current session identity.", flush=True)
            time.sleep(0.1)
        return tauri.returncode or 0
    finally:
        stop_process(tauri)
        stop_process(backend)
        config.clear()
        tauri_environment.pop("S04_DEV_BOOTSTRAP_SECRET", None)
        tauri_environment.pop("S04_BACKEND_CERT_PEM", None)
        for name in ("OPENAI_API_KEY", "S03_OPENAI_MODEL", "S03_CLOUD_EXECUTION_ENABLED"):
            tauri_environment.pop(name, None)


if __name__ == "__main__":
    try:
        raise SystemExit(run())
    except KeyboardInterrupt:
        raise SystemExit(130)
