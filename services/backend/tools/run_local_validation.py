"""Run S02 validation against the dedicated local container without printing secrets."""
import os
from pathlib import Path
import subprocess
import sys

from psycopg.conninfo import make_conninfo

secret = Path(os.environ["LOCALAPPDATA"]) / "NewEraSaaS" / "S02" / "postgres-password.txt"
dsn = make_conninfo(host="127.0.0.1", port=5433, dbname="s02_dev", user="s02_admin",
                    password=secret.read_text(encoding="utf-8").strip())
environment = os.environ | {"S02_TEST_ADMIN_DSN": dsn, "S02_REQUIRE_POSTGRES": "1"}
raise SystemExit(subprocess.call([sys.executable, "-m", "pytest", "-q", *sys.argv[1:]], env=environment))
