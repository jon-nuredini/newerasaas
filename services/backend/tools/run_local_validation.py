"""Run backend validation with restricted PostgreSQL and no inherited Cloud execution."""
import os
from pathlib import Path
import subprocess
import sys

from psycopg.conninfo import make_conninfo

_PROVIDER_ENVIRONMENT = (
    "OPENAI_API_KEY",
    "S03_CLOUD_EXECUTION_ENABLED",
    "S03_OPENAI_MODEL",
    "S03_DETERMINISTIC_PROVIDER",
    "S03_EVALUATION_SCENARIO_IDS",
)


def validation_environment(parent: dict[str, str], admin_dsn: str) -> dict[str, str]:
    """Build an isolated pytest environment that cannot inherit provider access."""
    environment = dict(parent)
    for name in _PROVIDER_ENVIRONMENT:
        environment.pop(name, None)
    environment.update({"S02_TEST_ADMIN_DSN": admin_dsn, "S02_REQUIRE_POSTGRES": "1"})
    return environment


def main(argv: list[str] | None = None) -> int:
    secret = Path(os.environ["LOCALAPPDATA"]) / "NewEraSaaS" / "S02" / "postgres-password.txt"
    dsn = make_conninfo(
        host="127.0.0.1",
        port=5433,
        dbname="s02_dev",
        user="s02_admin",
        password=secret.read_text(encoding="utf-8").strip(),
    )
    environment = validation_environment(dict(os.environ), dsn)
    return subprocess.call(
        [sys.executable, "-m", "pytest", "-q", *(argv if argv is not None else sys.argv[1:])],
        env=environment,
    )


if __name__ == "__main__":
    raise SystemExit(main())
