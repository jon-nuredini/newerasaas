"""Development-only DPAPI credential storage and conservative Cloud request budget."""

from __future__ import annotations

import asyncio
import csv
import ctypes
import json
import os
import subprocess
import tempfile
import threading
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

MAX_REQUESTS = 44
MAX_INPUT_TOKEN_PROXY_BYTES = 300_000
MAX_OUTPUT_TOKENS = 52_800
MAX_OUTPUT_TOKENS_PER_REQUEST = 1_200
MAX_ESTIMATED_COST_NANO_USD = 1_000_000_000
INPUT_NANO_USD_PER_TOKEN = 750
OUTPUT_NANO_USD_PER_TOKEN = 4_500
_ENTROPY = b"NewEraSaaS:S03:development-secrets:v1"
_SYSTEM_SID = "S-1-5-18"
_FORBIDDEN_ACES = ("S-1-1-0", "S-1-5-11", "S-1-5-32-545", "EVERYONE", "AUTHENTICATED USERS")


class DevelopmentSecretError(RuntimeError):
    """Safe error for missing, invalid or inaccessible development secret state."""


class CloudBudgetExceeded(RuntimeError):
    """Raised before dispatch when a local Cloud validation budget would be exceeded."""


class CloudReservationError(RuntimeError):
    """Raised when a request reservation has an invalid lifecycle transition."""


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


def _dpapi_protect(clear: bytes) -> bytes:
    if os.name != "nt":
        raise DevelopmentSecretError("Windows user-scoped credential protection is unavailable")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(_DataBlob), ctypes.c_wchar_p, ctypes.POINTER(_DataBlob), ctypes.c_void_p,
        ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(_DataBlob),
    ]
    crypt32.CryptProtectData.restype = ctypes.c_int
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    source_buffer = (ctypes.c_ubyte * len(clear)).from_buffer_copy(clear)
    entropy_buffer = (ctypes.c_ubyte * len(_ENTROPY)).from_buffer_copy(_ENTROPY)
    source = _DataBlob(len(clear), ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    entropy = _DataBlob(len(_ENTROPY), ctypes.cast(entropy_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output = _DataBlob()
    if not crypt32.CryptProtectData(
        ctypes.byref(source), "New Era SaaS S03 development data", ctypes.byref(entropy),
        None, None, 1, ctypes.byref(output),
    ):
        raise DevelopmentSecretError("Windows user-scoped credential protection failed")
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        kernel32.LocalFree(output.pbData)


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    if os.name != "nt":
        raise DevelopmentSecretError("Windows user-scoped credential protection is unavailable")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DataBlob), ctypes.POINTER(ctypes.c_wchar_p), ctypes.POINTER(_DataBlob),
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(_DataBlob),
    ]
    crypt32.CryptUnprotectData.restype = ctypes.c_int
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    source_buffer = (ctypes.c_ubyte * len(ciphertext)).from_buffer_copy(ciphertext)
    entropy_buffer = (ctypes.c_ubyte * len(_ENTROPY)).from_buffer_copy(_ENTROPY)
    source = _DataBlob(len(ciphertext), ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    entropy = _DataBlob(len(_ENTROPY), ctypes.cast(entropy_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output = _DataBlob()
    description = ctypes.c_wchar_p()
    if not crypt32.CryptUnprotectData(
        ctypes.byref(source), ctypes.byref(description), ctypes.byref(entropy), None, None,
        1, ctypes.byref(output),
    ):
        raise DevelopmentSecretError("Development credential data is invalid or unavailable")
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        if description:
            kernel32.LocalFree(ctypes.cast(description, ctypes.c_void_p))
        kernel32.LocalFree(output.pbData)


def _current_identity() -> tuple[str, str]:
    try:
        result = subprocess.run(
            ["whoami.exe", "/user", "/fo", "csv", "/nh"],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        row = next(csv.reader(result.stdout.splitlines()))
        account_name, sid = row[0].strip(), row[-1].strip()
    except Exception as error:
        raise DevelopmentSecretError("Current Windows user identity could not be verified") from error
    if not sid.startswith("S-1-"):
        raise DevelopmentSecretError("Current Windows user identity is invalid")
    if not account_name:
        raise DevelopmentSecretError("Current Windows user identity is invalid")
    return sid, account_name


def _set_private_acl(path: Path, *, directory: bool) -> None:
    sid, account_name = _current_identity()
    current_right = "(OI)(CI)F" if directory else "F"
    system_right = "(OI)(CI)F" if directory else "F"
    try:
        result = subprocess.run(
            [
                "icacls.exe", str(path), "/inheritance:r", "/grant:r",
                f"*{sid}:{current_right}", f"*{_SYSTEM_SID}:{system_right}",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception as error:
        raise DevelopmentSecretError("Development secret access controls could not be set") from error
    if result.returncode != 0:
        raise DevelopmentSecretError("Development secret access controls could not be set")
    check = subprocess.run(
        ["icacls.exe", str(path)], capture_output=True, text=True, timeout=10,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    output = (check.stdout + check.stderr).upper()
    if check.returncode != 0 or account_name.upper() not in output or "NT AUTHORITY\\SYSTEM" not in output:
        raise DevelopmentSecretError("Development secret access controls could not be verified")
    if any(ace in output for ace in _FORBIDDEN_ACES):
        raise DevelopmentSecretError("Development secret access controls are too broad")


def _reject_reparse_point(path: Path) -> None:
    if os.name == "nt" and os.path.lexists(path):
        attributes = ctypes.windll.kernel32.GetFileAttributesW(str(path))
        if attributes == 0xFFFFFFFF or attributes & 0x400:
            raise DevelopmentSecretError("Development secret path is unavailable")
    elif path.is_symlink():
        raise DevelopmentSecretError("Development secret path is unavailable")


def _atomic_protected_write(path: Path, clear: bytes, *, secure_file: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _reject_reparse_point(path.parent)
    _reject_reparse_point(path)
    protected = _dpapi_protect(clear)
    temporary_name = None
    try:
        descriptor, temporary_name = tempfile.mkstemp(prefix=".s03-", dir=path.parent)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(protected)
            stream.flush()
            os.fsync(stream.fileno())
        temporary = Path(temporary_name)
        if secure_file:
            _set_private_acl(temporary, directory=False)
        os.replace(temporary, path)
        _set_private_acl(path, directory=False)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


class DevelopmentCloudSecrets:
    """Stores development API credentials and budget state under user-scoped DPAPI."""

    def __init__(self, directory: Path | None = None):
        base = Path(os.environ.get("LOCALAPPDATA", ""))
        if directory is None:
            if not base.is_absolute():
                raise DevelopmentSecretError("Windows local application data is unavailable")
            directory = base / "NewEraSaaS" / "S03"
        self.directory = directory
        self.credential_path = directory / "openai-credential.dpapi"
        self.budget_path = directory / "cloud-budget.dpapi"
        self.lock_path = directory / "cloud-budget.lock"
        self._directory_ready = False
        self._credential_acl_verified = False
        self._budget_acl_verified = False
        self._lock_acl_verified = False

    def _ensure_directory(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        _reject_reparse_point(self.directory)
        if not self._directory_ready:
            _set_private_acl(self.directory, directory=True)
            self._directory_ready = True

    def store_credential(self, credential: str) -> None:
        if not isinstance(credential, str) or not credential or len(credential) > 8192:
            raise DevelopmentSecretError("Development credential input is invalid")
        if "\r" in credential or "\n" in credential or "\0" in credential:
            raise DevelopmentSecretError("Development credential input is invalid")
        self._check_existing(self.credential_path)
        self._ensure_directory()
        _atomic_protected_write(self.credential_path, credential.encode("utf-8"), secure_file=True)
        self._credential_acl_verified = True

    def load_credential(self) -> str | None:
        self._check_existing(self.credential_path)
        if not self.credential_path.exists():
            return None
        self._ensure_directory()
        if not self._credential_acl_verified:
            _set_private_acl(self.credential_path, directory=False)
            self._credential_acl_verified = True
        if self.credential_path.stat().st_size > 16 * 1024:
            raise DevelopmentSecretError("Development credential data is invalid or unavailable")
        try:
            value = _dpapi_unprotect(self.credential_path.read_bytes()).decode("utf-8")
        except (UnicodeDecodeError, OSError) as error:
            raise DevelopmentSecretError("Development credential data is invalid or unavailable") from error
        if not value or len(value) > 8192 or any(char in value for char in "\r\n\0"):
            raise DevelopmentSecretError("Development credential data is invalid or unavailable")
        return value

    def remove_credential(self) -> bool:
        self._check_existing(self.credential_path)
        if not self.credential_path.exists():
            return False
        self._ensure_directory()
        if not self._credential_acl_verified:
            _set_private_acl(self.credential_path, directory=False)
            self._credential_acl_verified = True
        self.credential_path.unlink()
        self._credential_acl_verified = False
        return True

    def budget_snapshot(self) -> dict[str, int]:
        with self._budget_file_lock():
            state = self._read_budget_state(migrate=True)
            if _recover_interrupted_reservations(state):
                self._write_budget_state(state)
            return _aggregate_snapshot(state)

    def read_aggregate_snapshot(self) -> dict[str, int]:
        """Read aggregate counters without migration or interrupted-reservation recovery."""
        with self._budget_file_lock():
            state = self._read_budget_state(migrate=False)
            return _aggregate_snapshot(state)

    def read_request_lifecycle(self, run_id: UUID, correlation_id: UUID) -> dict[str, Any]:
        """Read sanitized request accounting without migrating or recovering the ledger."""
        with self._budget_file_lock():
            state = self._read_budget_state(migrate=False)
            if state.get("version") != 2 or not isinstance(state.get("reservations"), list):
                return {"available": False, "reason": "legacy_unattributed"}
            rows = []
            for item in state["reservations"]:
                if item["run_id"] != str(run_id) or item["correlation_id"] != str(correlation_id):
                    continue
                rows.append({
                    "reservation_id": item["reservation_id"],
                    "provider_id": item["provider_id"],
                    "model_id": item["model_id"],
                    "reserved_input_bytes": item["reserved_input_bytes"],
                    "reserved_output_tokens": item["reserved_output_tokens"],
                    "reserved_cost_nano_usd": item["reserved_cost_nano_usd"],
                    "reservation_timestamp": item["reservation_timestamp"],
                    "dispatch_initiated": item["dispatch_initiated_at"] is not None,
                    "dispatch_initiated_at": item["dispatch_initiated_at"],
                    "terminal_outcome": item["terminal_outcome"],
                    "terminal_timestamp": item["terminal_timestamp"],
                    "provider_input_tokens_reported": item["provider_input_tokens"],
                    "provider_output_tokens_reported": item["provider_output_tokens"],
                })
            return {
                "available": True,
                "reservations": rows,
                "remaining_capacity": {
                    "provider_requests": max(0, MAX_REQUESTS - state["requests_reserved"]),
                    "input_byte_proxy_units": max(0, MAX_INPUT_TOKEN_PROXY_BYTES - state["input_bytes_reserved"]),
                    "output_tokens": max(0, MAX_OUTPUT_TOKENS - state["output_tokens_reserved"]),
                    "estimated_cost_nano_usd": max(0, MAX_ESTIMATED_COST_NANO_USD - state["estimated_cost_nano_usd"]),
                },
            }

    def reserve(
        self,
        payload: dict[str, Any],
        output_tokens: int,
        *,
        run_id: UUID,
        correlation_id: UUID,
        provider_id: str,
        model_id: str,
    ) -> str:
        encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        input_upper_bound = len(encoded)
        if not 1 <= output_tokens <= MAX_OUTPUT_TOKENS_PER_REQUEST:
            raise CloudBudgetExceeded("Cloud output reservation is outside the local limit")
        if not _valid_bounded_identifier(provider_id, 64) or not _valid_bounded_identifier(model_id, 256):
            raise CloudBudgetExceeded("Cloud provider configuration is invalid")
        with self._budget_file_lock():
            state = self._read_budget_state(migrate=True)
            _recover_interrupted_reservations(state)
            new_requests = state["requests_reserved"] + 1
            new_input = state["input_bytes_reserved"] + input_upper_bound
            new_output = state["output_tokens_reserved"] + output_tokens
            estimate = new_input * INPUT_NANO_USD_PER_TOKEN + new_output * OUTPUT_NANO_USD_PER_TOKEN
            if new_requests > MAX_REQUESTS:
                raise CloudBudgetExceeded("Cloud validation request limit reached")
            if new_input > MAX_INPUT_TOKEN_PROXY_BYTES:
                raise CloudBudgetExceeded("Cloud validation input limit reached")
            if new_output > MAX_OUTPUT_TOKENS:
                raise CloudBudgetExceeded("Cloud validation output limit reached")
            if estimate > MAX_ESTIMATED_COST_NANO_USD:
                raise CloudBudgetExceeded("Cloud validation estimated cost limit reached")
            state.update({
                "requests_reserved": new_requests,
                "input_bytes_reserved": new_input,
                "output_tokens_reserved": new_output,
                "estimated_cost_nano_usd": estimate,
            })
            reservation_id = str(uuid4())
            state["reservations"].append({
                "reservation_id": reservation_id,
                "run_id": str(run_id),
                "correlation_id": str(correlation_id),
                "provider_id": provider_id,
                "model_id": model_id,
                "reserved_input_bytes": input_upper_bound,
                "reserved_output_tokens": output_tokens,
                "reserved_cost_nano_usd": input_upper_bound * INPUT_NANO_USD_PER_TOKEN
                + output_tokens * OUTPUT_NANO_USD_PER_TOKEN,
                "reservation_timestamp": _utc_now(),
                "process_id": os.getpid(),
                "dispatch_initiated_at": None,
                "terminal_outcome": None,
                "terminal_timestamp": None,
                "provider_input_tokens": None,
                "provider_output_tokens": None,
            })
            self._write_budget_state(state)
            return reservation_id

    def mark_dispatch_initiated(self, reservation_id: str) -> None:
        with self._budget_file_lock():
            state = self._read_budget_state(migrate=True)
            _recover_interrupted_reservations(state)
            reservation = _find_reservation(state, reservation_id)
            if reservation["terminal_outcome"] is not None or reservation["dispatch_initiated_at"] is not None:
                raise CloudReservationError("Cloud request dispatch transition is invalid")
            reservation["dispatch_initiated_at"] = _utc_now()
            self._write_budget_state(state)

    def finish_reservation(
        self,
        reservation_id: str,
        outcome: str,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
    ) -> bool:
        if outcome not in {"completed", "provider_failed", "cancelled_uncertain", "uncertain", "not_dispatched"}:
            raise CloudReservationError("Cloud request terminal outcome is invalid")
        for value in (input_tokens, output_tokens):
            if value is not None and (type(value) is not int or value < 0):
                raise CloudReservationError("Cloud usage metadata is invalid")
        with self._budget_file_lock():
            state = self._read_budget_state(migrate=True)
            _recover_interrupted_reservations(state)
            reservation = _find_reservation(state, reservation_id)
            if reservation["terminal_outcome"] is not None:
                same = (
                    reservation["terminal_outcome"] == outcome
                    and reservation["provider_input_tokens"] == input_tokens
                    and reservation["provider_output_tokens"] == output_tokens
                )
                if same:
                    return False
                raise CloudReservationError("Cloud request was already finalized")
            if outcome == "not_dispatched" and reservation["dispatch_initiated_at"] is not None:
                raise CloudReservationError("Dispatched Cloud request cannot be marked not dispatched")
            if outcome != "not_dispatched" and reservation["dispatch_initiated_at"] is None:
                raise CloudReservationError("Cloud request was not marked for dispatch")
            reservation["terminal_outcome"] = outcome
            reservation["terminal_timestamp"] = _utc_now()
            reservation["provider_input_tokens"] = input_tokens
            reservation["provider_output_tokens"] = output_tokens
            if input_tokens is not None:
                state["provider_input_tokens_reported"] += input_tokens
            if output_tokens is not None:
                state["provider_output_tokens_reported"] += output_tokens
            self._write_budget_state(state)
            return True

    def reset_budget(self) -> None:
        with self._budget_file_lock():
            self._write_budget_state(_new_budget_state())

    def _check_existing(self, path: Path) -> None:
        _reject_reparse_point(path.parent)
        _reject_reparse_point(path)

    def _verify_existing_file(self, path: Path) -> None:
        _set_private_acl(path, directory=False)

    @contextmanager
    def _budget_file_lock(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        self._ensure_directory()
        _reject_reparse_point(self.lock_path)
        lock_preexisting = self.lock_path.exists()
        with self.lock_path.open("a+b") as stream:
            if not self._lock_acl_verified:
                if lock_preexisting:
                    _set_private_acl(self.lock_path, directory=False)
                self._lock_acl_verified = True
            stream.seek(0, os.SEEK_END)
            if stream.tell() == 0:
                stream.write(b"0")
                stream.flush()
            stream.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == "nt":
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

    def _read_budget_state(self, *, migrate: bool = False) -> dict[str, Any]:
        _reject_reparse_point(self.budget_path)
        if not self.budget_path.exists():
            return _new_budget_state()
        if not self._budget_acl_verified:
            self._verify_existing_file(self.budget_path)
            self._budget_acl_verified = True
        try:
            if self.budget_path.stat().st_size > 128 * 1024:
                raise ValueError("invalid budget data")
            state = json.loads(_dpapi_unprotect(self.budget_path.read_bytes()))
            if not isinstance(state, dict):
                raise ValueError("invalid budget data")
            if state.get("version") == 1:
                if set(state) != set(_legacy_budget_state()) or any(
                    type(value) is not int or value < 0 for value in state.values()
                ):
                    raise ValueError("invalid legacy budget data")
                legacy = state.copy()
                state = _new_budget_state()
                for field in _AGGREGATE_FIELDS:
                    state[field] = legacy[field]
                state["legacy_unattributed"] = legacy
                state["legacy_migrated_at"] = _utc_now()
                if not migrate:
                    return _aggregate_snapshot(state)
            _validate_budget_state(state)
            return state
        except Exception as error:
            raise DevelopmentSecretError("Cloud validation budget data is invalid or unavailable") from error

    def _write_budget_state(self, state: dict[str, Any]) -> None:
        _validate_budget_state(state)
        secure_file = not self.budget_path.exists()
        _atomic_protected_write(
            self.budget_path,
            json.dumps(state, separators=(",", ":")).encode("ascii"),
            secure_file=secure_file,
        )
        self._budget_acl_verified = True


def _empty_budget_state() -> dict[str, int]:
    return {
        "version": 1,
        "requests_reserved": 0,
        "input_bytes_reserved": 0,
        "output_tokens_reserved": 0,
        "estimated_cost_nano_usd": 0,
        "provider_input_tokens_reported": 0,
        "provider_output_tokens_reported": 0,
    }


_AGGREGATE_FIELDS = tuple(field for field in _empty_budget_state() if field != "version")


def _legacy_budget_state() -> dict[str, int]:
    return _empty_budget_state()


def _new_budget_state() -> dict[str, Any]:
    state: dict[str, Any] = _empty_budget_state()
    state.update({
        "version": 2,
        "reservations": [],
        "legacy_unattributed": None,
        "legacy_migrated_at": None,
    })
    return state


def _aggregate_snapshot(state: dict[str, Any]) -> dict[str, int]:
    return {"version": state["version"], **{field: state[field] for field in _AGGREGATE_FIELDS}}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _valid_bounded_identifier(value: object, maximum: int) -> bool:
    return isinstance(value, str) and 1 <= len(value) <= maximum and not any(ord(char) < 32 for char in value)


def _find_reservation(state: dict[str, Any], reservation_id: str) -> dict[str, Any]:
    if not isinstance(reservation_id, str):
        raise CloudReservationError("Cloud request reservation was not found")
    for reservation in state["reservations"]:
        if reservation["reservation_id"] == reservation_id:
            return reservation
    raise CloudReservationError("Cloud request reservation was not found")


def _process_is_running(process_id: int) -> bool:
    if process_id == os.getpid():
        return True
    if os.name == "nt":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        kernel32.GetExitCodeProcess.restype = ctypes.c_int
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_int
        handle = kernel32.OpenProcess(0x1000, 0, process_id)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            exit_code = ctypes.c_uint32()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return False
            return exit_code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(process_id, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _recover_interrupted_reservations(state: dict[str, Any]) -> bool:
    changed = False
    for reservation in state["reservations"]:
        if reservation["terminal_outcome"] is not None:
            continue
        if _process_is_running(reservation["process_id"]):
            continue
        reservation["terminal_outcome"] = (
            "uncertain" if reservation["dispatch_initiated_at"] is not None else "not_dispatched"
        )
        reservation["terminal_timestamp"] = _utc_now()
        changed = True
    return changed


def _validate_budget_state(state: dict[str, Any]) -> None:
    expected = set(_new_budget_state())
    if set(state) != expected or state.get("version") != 2:
        raise ValueError("invalid budget data")
    for field in _AGGREGATE_FIELDS:
        if type(state[field]) is not int or state[field] < 0:
            raise ValueError("invalid budget data")
    if not isinstance(state["reservations"], list) or len(state["reservations"]) > MAX_REQUESTS:
        raise ValueError("invalid budget data")
    ids: set[str] = set()
    required = {
        "reservation_id", "run_id", "correlation_id", "provider_id", "model_id",
        "reserved_input_bytes", "reserved_output_tokens", "reserved_cost_nano_usd",
        "reservation_timestamp", "process_id", "dispatch_initiated_at", "terminal_outcome",
        "terminal_timestamp", "provider_input_tokens", "provider_output_tokens",
    }
    allowed_outcomes = {None, "completed", "provider_failed", "cancelled_uncertain", "uncertain", "not_dispatched"}
    for item in state["reservations"]:
        if not isinstance(item, dict) or set(item) != required:
            raise ValueError("invalid budget data")
        try:
            UUID(item["reservation_id"])
            UUID(item["run_id"])
            UUID(item["correlation_id"])
        except (ValueError, TypeError, AttributeError):
            raise ValueError("invalid budget data") from None
        if item["reservation_id"] in ids:
            raise ValueError("invalid budget data")
        ids.add(item["reservation_id"])
        if not _valid_bounded_identifier(item["provider_id"], 64) or not _valid_bounded_identifier(item["model_id"], 256):
            raise ValueError("invalid budget data")
        for field in ("reserved_input_bytes", "reserved_output_tokens", "reserved_cost_nano_usd", "process_id"):
            if type(item[field]) is not int or item[field] < 0 or (field == "process_id" and item[field] == 0):
                raise ValueError("invalid budget data")
        if item["terminal_outcome"] not in allowed_outcomes:
            raise ValueError("invalid budget data")
        for field in ("provider_input_tokens", "provider_output_tokens"):
            if item[field] is not None and (type(item[field]) is not int or item[field] < 0):
                raise ValueError("invalid budget data")
        for field in ("reservation_timestamp", "dispatch_initiated_at", "terminal_timestamp"):
            if item[field] is not None and (not isinstance(item[field], str) or len(item[field]) > 40):
                raise ValueError("invalid budget data")
        if (item["terminal_outcome"] is None) != (item["terminal_timestamp"] is None):
            raise ValueError("invalid budget data")
        if item["terminal_outcome"] == "not_dispatched" and item["dispatch_initiated_at"] is not None:
            raise ValueError("invalid budget data")
        if item["terminal_outcome"] not in (None, "not_dispatched") and item["dispatch_initiated_at"] is None:
            raise ValueError("invalid budget data")
        if item["dispatch_initiated_at"] is not None and item["reservation_timestamp"] is None:
            raise ValueError("invalid budget data")
    legacy = state["legacy_unattributed"]
    if legacy is not None and (not isinstance(legacy, dict) or set(legacy) != set(_legacy_budget_state())
                               or any(type(value) is not int or value < 0 for value in legacy.values())):
        raise ValueError("invalid budget data")
    baseline = legacy or _empty_budget_state()
    expected_totals = {
        "requests_reserved": baseline["requests_reserved"] + len(state["reservations"]),
        "input_bytes_reserved": baseline["input_bytes_reserved"] + sum(
            item["reserved_input_bytes"] for item in state["reservations"]
        ),
        "output_tokens_reserved": baseline["output_tokens_reserved"] + sum(
            item["reserved_output_tokens"] for item in state["reservations"]
        ),
        "estimated_cost_nano_usd": baseline["estimated_cost_nano_usd"] + sum(
            item["reserved_cost_nano_usd"] for item in state["reservations"]
        ),
        "provider_input_tokens_reported": baseline["provider_input_tokens_reported"] + sum(
            item["provider_input_tokens"] or 0 for item in state["reservations"]
        ),
        "provider_output_tokens_reported": baseline["provider_output_tokens_reported"] + sum(
            item["provider_output_tokens"] or 0 for item in state["reservations"]
        ),
    }
    if any(state[field] != value for field, value in expected_totals.items()):
        raise ValueError("invalid budget data")


class CloudRequestBudget:
    """Per-adapter serialized request reservations, optionally persisted with DPAPI."""

    def __init__(self, secrets_store: DevelopmentCloudSecrets | None = None):
        self._store = secrets_store
        self._memory = _new_budget_state()
        self._lock = asyncio.Lock()
        self._memory_lock = threading.Lock()

    async def reserve(
        self,
        payload: dict[str, Any],
        output_tokens: int,
        *,
        run_id: UUID | None = None,
        correlation_id: UUID | None = None,
        provider_id: str = "test-provider",
        model_id: str = "test-model",
    ) -> str:
        reservation_run_id = run_id or uuid4()
        reservation_correlation_id = correlation_id or uuid4()
        async with self._lock:
            if self._store is not None:
                return self._store.reserve(
                    payload, output_tokens, run_id=reservation_run_id,
                    correlation_id=reservation_correlation_id, provider_id=provider_id, model_id=model_id,
                )
            with self._memory_lock:
                return _reserve_in_memory(
                    self._memory, payload, output_tokens, run_id=reservation_run_id,
                    correlation_id=reservation_correlation_id, provider_id=provider_id, model_id=model_id,
                )

    async def mark_dispatch_initiated(self, reservation_id: str) -> None:
        async with self._lock:
            if self._store is not None:
                self._store.mark_dispatch_initiated(reservation_id)
            else:
                with self._memory_lock:
                    reservation = _find_reservation(self._memory, reservation_id)
                    if reservation["terminal_outcome"] is not None or reservation["dispatch_initiated_at"] is not None:
                        raise CloudReservationError("Cloud request dispatch transition is invalid")
                    reservation["dispatch_initiated_at"] = _utc_now()

    async def finish_reservation(
        self,
        reservation_id: str,
        outcome: str,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
    ) -> bool:
        if outcome not in {"completed", "provider_failed", "cancelled_uncertain", "uncertain", "not_dispatched"}:
            raise CloudReservationError("Cloud request terminal outcome is invalid")
        for value in (input_tokens, output_tokens):
            if value is not None and (type(value) is not int or value < 0):
                raise CloudReservationError("Cloud usage metadata is invalid")
        async with self._lock:
            if self._store is not None:
                return self._store.finish_reservation(
                    reservation_id, outcome, input_tokens, output_tokens
                )
            with self._memory_lock:
                reservation = _find_reservation(self._memory, reservation_id)
                if reservation["terminal_outcome"] is not None:
                    same = (
                        reservation["terminal_outcome"] == outcome
                        and reservation["provider_input_tokens"] == input_tokens
                        and reservation["provider_output_tokens"] == output_tokens
                    )
                    if same:
                        return False
                    raise CloudReservationError("Cloud request was already finalized")
                if outcome == "not_dispatched" and reservation["dispatch_initiated_at"] is not None:
                    raise CloudReservationError("Dispatched Cloud request cannot be marked not dispatched")
                if outcome != "not_dispatched" and reservation["dispatch_initiated_at"] is None:
                    raise CloudReservationError("Cloud request was not marked for dispatch")
                reservation.update({
                    "terminal_outcome": outcome,
                    "terminal_timestamp": _utc_now(),
                    "provider_input_tokens": input_tokens,
                    "provider_output_tokens": output_tokens,
                })
                if input_tokens is not None:
                    self._memory["provider_input_tokens_reported"] += input_tokens
                if output_tokens is not None:
                    self._memory["provider_output_tokens_reported"] += output_tokens
                return True

    def snapshot(self) -> dict[str, int]:
        if self._store is not None:
            return self._store.budget_snapshot()
        with self._memory_lock:
            return _aggregate_snapshot(self._memory)

    def read_aggregate_snapshot(self) -> dict[str, int]:
        if self._store is not None:
            return self._store.read_aggregate_snapshot()
        with self._memory_lock:
            return _aggregate_snapshot(self._memory)

    def read_request_lifecycle(self, run_id: UUID, correlation_id: UUID) -> dict[str, Any]:
        if self._store is not None:
            return self._store.read_request_lifecycle(run_id, correlation_id)
        with self._memory_lock:
            return {
                "available": True,
                "reservations": [
                    {
                        "reservation_id": item["reservation_id"],
                        "provider_id": item["provider_id"],
                        "model_id": item["model_id"],
                        "reserved_input_bytes": item["reserved_input_bytes"],
                        "reserved_output_tokens": item["reserved_output_tokens"],
                        "reserved_cost_nano_usd": item["reserved_cost_nano_usd"],
                        "reservation_timestamp": item["reservation_timestamp"],
                        "dispatch_initiated": item["dispatch_initiated_at"] is not None,
                        "dispatch_initiated_at": item["dispatch_initiated_at"],
                        "terminal_outcome": item["terminal_outcome"],
                        "terminal_timestamp": item["terminal_timestamp"],
                        "provider_input_tokens_reported": item["provider_input_tokens"],
                        "provider_output_tokens_reported": item["provider_output_tokens"],
                    }
                    for item in self._memory["reservations"]
                    if item["run_id"] == str(run_id)
                    and item["correlation_id"] == str(correlation_id)
                ],
                "remaining_capacity": {
                    "provider_requests": max(0, MAX_REQUESTS - self._memory["requests_reserved"]),
                    "input_byte_proxy_units": max(0, MAX_INPUT_TOKEN_PROXY_BYTES - self._memory["input_bytes_reserved"]),
                    "output_tokens": max(0, MAX_OUTPUT_TOKENS - self._memory["output_tokens_reserved"]),
                    "estimated_cost_nano_usd": max(0, MAX_ESTIMATED_COST_NANO_USD - self._memory["estimated_cost_nano_usd"]),
                },
            }


def _reserve_in_memory(
    state: dict[str, Any], payload: dict[str, Any], output_tokens: int, *,
    run_id: UUID, correlation_id: UUID, provider_id: str, model_id: str,
) -> str:
    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    input_bytes = state["input_bytes_reserved"] + len(encoded)
    output_total = state["output_tokens_reserved"] + output_tokens
    requests = state["requests_reserved"] + 1
    cost = input_bytes * INPUT_NANO_USD_PER_TOKEN + output_total * OUTPUT_NANO_USD_PER_TOKEN
    if not 1 <= output_tokens <= MAX_OUTPUT_TOKENS_PER_REQUEST:
        raise CloudBudgetExceeded("Cloud output reservation is outside the local limit")
    if requests > MAX_REQUESTS:
        raise CloudBudgetExceeded("Cloud validation request limit reached")
    if input_bytes > MAX_INPUT_TOKEN_PROXY_BYTES:
        raise CloudBudgetExceeded("Cloud validation input limit reached")
    if output_total > MAX_OUTPUT_TOKENS or cost > MAX_ESTIMATED_COST_NANO_USD:
        raise CloudBudgetExceeded("Cloud validation output or estimated cost limit reached")
    if not _valid_bounded_identifier(provider_id, 64) or not _valid_bounded_identifier(model_id, 256):
        raise CloudBudgetExceeded("Cloud provider configuration is invalid")
    state.update({
        "requests_reserved": requests,
        "input_bytes_reserved": input_bytes,
        "output_tokens_reserved": output_total,
        "estimated_cost_nano_usd": cost,
    })
    reservation_id = str(uuid4())
    state["reservations"].append({
        "reservation_id": reservation_id,
        "run_id": str(run_id),
        "correlation_id": str(correlation_id),
        "provider_id": provider_id,
        "model_id": model_id,
        "reserved_input_bytes": len(encoded),
        "reserved_output_tokens": output_tokens,
        "reserved_cost_nano_usd": len(encoded) * INPUT_NANO_USD_PER_TOKEN
        + output_tokens * OUTPUT_NANO_USD_PER_TOKEN,
        "reservation_timestamp": _utc_now(),
        "process_id": os.getpid(),
        "dispatch_initiated_at": None,
        "terminal_outcome": None,
        "terminal_timestamp": None,
        "provider_input_tokens": None,
        "provider_output_tokens": None,
    })
    return reservation_id
