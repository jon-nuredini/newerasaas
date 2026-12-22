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
from contextlib import contextmanager
from pathlib import Path
from typing import Any

MAX_REQUESTS = 40
MAX_INPUT_TOKEN_PROXY_BYTES = 300_000
MAX_OUTPUT_TOKENS = 48_000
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
            return self._read_budget_state()

    def reserve(self, payload: dict[str, Any], output_tokens: int) -> dict[str, int]:
        encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        input_upper_bound = len(encoded)
        if not 1 <= output_tokens <= MAX_OUTPUT_TOKENS_PER_REQUEST:
            raise CloudBudgetExceeded("Cloud output reservation is outside the local limit")
        with self._budget_file_lock():
            state = self._read_budget_state()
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
            self._write_budget_state(state)
            return state.copy()

    def record_provider_usage(self, input_tokens: int | None, output_tokens: int | None) -> None:
        with self._budget_file_lock():
            state = self._read_budget_state()
            state["provider_input_tokens_reported"] += max(0, input_tokens or 0)
            state["provider_output_tokens_reported"] += max(0, output_tokens or 0)
            self._write_budget_state(state)

    def reset_budget(self) -> None:
        with self._budget_file_lock():
            self._write_budget_state(_empty_budget_state())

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

    def _read_budget_state(self) -> dict[str, int]:
        _reject_reparse_point(self.budget_path)
        if not self.budget_path.exists():
            return _empty_budget_state()
        if not self._budget_acl_verified:
            self._verify_existing_file(self.budget_path)
            self._budget_acl_verified = True
        try:
            if self.budget_path.stat().st_size > 16 * 1024:
                raise ValueError("invalid budget data")
            state = json.loads(_dpapi_unprotect(self.budget_path.read_bytes()))
            expected = set(_empty_budget_state())
            if not isinstance(state, dict) or set(state) != expected:
                raise ValueError("invalid budget data")
            if any(type(value) is not int or value < 0 for value in state.values()):
                raise ValueError("invalid budget data")
            return state
        except Exception as error:
            raise DevelopmentSecretError("Cloud validation budget data is invalid or unavailable") from error

    def _write_budget_state(self, state: dict[str, int]) -> None:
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


class CloudRequestBudget:
    """Per-adapter serialized request reservations, optionally persisted with DPAPI."""

    def __init__(self, secrets_store: DevelopmentCloudSecrets | None = None):
        self._store = secrets_store
        self._memory = _empty_budget_state()
        self._lock = asyncio.Lock()
        self._memory_lock = threading.Lock()

    async def reserve(self, payload: dict[str, Any], output_tokens: int) -> None:
        async with self._lock:
            if self._store is not None:
                self._store.reserve(payload, output_tokens)
                return
            with self._memory_lock:
                _reserve_in_memory(self._memory, payload, output_tokens)

    async def record_provider_usage(self, input_tokens: int | None, output_tokens: int | None) -> None:
        async with self._lock:
            if self._store is not None:
                self._store.record_provider_usage(input_tokens, output_tokens)
            else:
                with self._memory_lock:
                    self._memory["provider_input_tokens_reported"] += max(0, input_tokens or 0)
                    self._memory["provider_output_tokens_reported"] += max(0, output_tokens or 0)

    def snapshot(self) -> dict[str, int]:
        if self._store is not None:
            return self._store.budget_snapshot()
        with self._memory_lock:
            return self._memory.copy()


def _reserve_in_memory(state: dict[str, int], payload: dict[str, Any], output_tokens: int) -> None:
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
    state.update({
        "requests_reserved": requests,
        "input_bytes_reserved": input_bytes,
        "output_tokens_reserved": output_total,
        "estimated_cost_nano_usd": cost,
    })
