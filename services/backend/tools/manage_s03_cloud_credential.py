"""Manage the development-only OpenAI credential without command-line secret input."""

from __future__ import annotations

import argparse
import getpass
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from s04.dev_cloud_security import DevelopmentCloudSecrets, DevelopmentSecretError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("set", "remove", "status", "reset-budget"))
    action = parser.parse_args().action
    store = DevelopmentCloudSecrets()
    try:
        if action == "set":
            first = getpass.getpass("Development API key (input hidden): ")
            second = getpass.getpass("Confirm development API key: ")
            if not first or first != second:
                print("Credential was not stored: empty input or confirmation mismatch.")
                return 2
            store.store_credential(first)
            first = second = ""
            print("Development credential stored with Windows user-scoped protection.")
        elif action == "remove":
            removed = store.remove_credential()
            print("Development credential removed." if removed else "No development credential was stored.")
        elif action == "reset-budget":
            store.reset_budget()
            print("Local Cloud validation budget reset.")
        else:
            configured = store.load_credential() is not None
            budget = store.budget_snapshot()
            print(f"Development credential configured: {'yes' if configured else 'no'}")
            print(
                "Validation reservations: "
                f"{budget['requests_reserved']} requests, "
                f"{budget['input_bytes_reserved']} input-byte upper bound, "
                f"{budget['output_tokens_reserved']} output tokens, "
                f"${budget['estimated_cost_nano_usd'] / 1_000_000_000:.6f} estimated."
            )
        return 0
    except DevelopmentSecretError:
        print("Development credential state is unavailable or invalid; Cloud execution stays disabled.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
