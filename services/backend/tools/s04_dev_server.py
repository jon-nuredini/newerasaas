"""Serve the opt-in S04 synthetic API over loopback HTTPS only."""
import asyncio
import json
import logging
import logging.handlers
import os
import queue
import ssl
import sys
import tempfile
from pathlib import Path

from s02.database import create_application_engine
from s04.dev_app import create_s04_demo_app
from s04.observability import RedactingFilter

_diagnostic_listener = None


class _BestEffortQueueHandler(logging.handlers.QueueHandler):
    """Never wait for an optional diagnostic sink or recurse on a full queue."""

    def enqueue(self, record):
        try:
            self.queue.put_nowait(record)
        except queue.Full:
            return


class _BestEffortStreamHandler(logging.StreamHandler):
    def emit(self, record):
        try:
            message = self.format(record)
            self.stream.write(message + self.terminator)
            self.flush()
        except Exception:
            return


def configure_execution_diagnostics():
    """Send only redacted structured execution metadata to the dev terminal."""
    global _diagnostic_listener
    logger = logging.getLogger("foundation.diagnostic")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not any(getattr(handler, "_foundation_s04_diagnostic", False) for handler in logger.handlers):
        messages = queue.Queue(maxsize=256)
        sink = _BestEffortStreamHandler(sys.stderr)
        sink.setLevel(logging.INFO)
        sink.addFilter(RedactingFilter())
        listener = logging.handlers.QueueListener(messages, sink, respect_handler_level=True)
        listener.start()
        handler = _BestEffortQueueHandler(messages)
        handler._foundation_s04_diagnostic = True
        logger.addHandler(handler)
        _diagnostic_listener = listener


def read_startup_message():
    line = sys.stdin.readline(64 * 1024 + 1)
    if not line or len(line) > 64 * 1024:
        raise RuntimeError("S04 development startup message is missing or too large")
    config = json.loads(line)
    required = {
        "bootstrap_secret", "signing_key_hex", "database_dsn", "certificate_pem", "private_key_pem"
    }
    if set(config) != required:
        raise RuntimeError("S04 development startup configuration is invalid")
    return config


async def serve(config):
    secret_directory = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "NewEraSaaS" / "S04"
    secret_directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".s04-tls-", dir=secret_directory) as directory:
        temp = Path(directory)
        cert_path = temp / "backend-cert.pem"
        key_path = temp / "backend-key.pem"
        cert_path.write_text(config.pop("certificate_pem"), encoding="ascii")
        key_path.write_text(config.pop("private_key_pem"), encoding="ascii")
        if os.name != "nt":
            os.chmod(temp, 0o700)
            os.chmod(cert_path, 0o600)
            os.chmod(key_path, 0o600)

        signing_key = bytes.fromhex(config.pop("signing_key_hex"))
        bootstrap_secret = config.pop("bootstrap_secret")
        database_dsn = config.pop("database_dsn")
        configure_execution_diagnostics()
        engine = create_application_engine(database_dsn, pool_size=5, max_overflow=0)
        mock_adapter = None
        if os.environ.get("S03_MOCK_OPENAI_RESPONSES") == "1":
            from s04.dev_mock_openai import create_network_inert_openai_adapter

            mock_adapter = create_network_inert_openai_adapter()
            app = create_s04_demo_app(
                engine,
                signing_key,
                bootstrap_secret,
                cloud_adapter_override=mock_adapter,
            )
        else:
            app = create_s04_demo_app(engine, signing_key, bootstrap_secret)
        import uvicorn

        uvicorn_config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=8766,
            ssl_certfile=str(cert_path),
            ssl_keyfile=str(key_path),
            ssl_version=ssl.PROTOCOL_TLS_SERVER,
            log_level="warning",
            access_log=False,
        )
        uvicorn_config.load()
        del signing_key
        del bootstrap_secret
        del database_dsn

    server = uvicorn.Server(uvicorn_config)
    task = asyncio.create_task(server.serve())
    while not server.started:
        if task.done():
            await task
            raise RuntimeError("S04 HTTPS backend failed during startup")
        await asyncio.sleep(0.02)
    print("S04_SERVER_READY", flush=True)
    try:
        await task
    finally:
        if mock_adapter is not None:
            await mock_adapter.aclose()


if __name__ == "__main__":
    message = read_startup_message()
    asyncio.run(serve(message))
