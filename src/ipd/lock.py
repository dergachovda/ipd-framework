"""Atomic file lock and stale-lock diagnostics for .ipd/nextid.lock."""

from __future__ import annotations

import ctypes
import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from ipd.errors import EXIT_IO, IpdError
from ipd.paths import to_posix, utc_now_iso

DEFAULT_TIMEOUT_S = 5.0
DEFAULT_STALE_TTL_S = 30.0


def _is_pid_alive(pid: int) -> bool:
    """Return True if process with pid appears alive on the local host."""
    if pid <= 0:
        return False
    if os.name == "nt":
        process_query_limited_information = 0x1000
        handle = ctypes.windll.kernel32.OpenProcess(process_query_limited_information, False, pid)
        if not handle:
            err = ctypes.GetLastError()
            # ERROR_ACCESS_DENIED (5) means process exists; ERROR_INVALID_PARAMETER (87) means it does not
            return err == 5
        try:
            exit_code = ctypes.c_ulong()
            still_active = 259
            if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return exit_code.value == still_active
            return True
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def inspect_lock(lock_path: Path, *, stale_ttl_s: float = DEFAULT_STALE_TTL_S) -> dict[str, Any] | None:
    """Inspect lock_path and report staleness metadata, or None if unlocked."""
    if not lock_path.exists():
        return None

    pid: int | None = None
    created: str | None = None
    age_seconds: float | None = None
    stale = False
    reason: str | None = None

    try:
        payload = json.loads(lock_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            raw_pid = payload.get("pid")
            if isinstance(raw_pid, int):
                pid = raw_pid
            raw_created = payload.get("created")
            if isinstance(raw_created, str):
                created = raw_created
                dt = datetime.fromisoformat(raw_created.replace("Z", "+00:00"))
                age_seconds = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds())
    except (OSError, ValueError, TypeError):
        stale = True
        reason = "corrupt_lock"

    if age_seconds is None:
        try:
            age_seconds = max(0.0, time.time() - lock_path.stat().st_mtime)
        except OSError:
            age_seconds = 0.0

    if not stale:
        if age_seconds > stale_ttl_s:
            stale = True
            reason = "ttl_expired"
        elif pid is not None and not _is_pid_alive(pid):
            stale = True
            reason = "dead_pid"

    return {
        "path": to_posix(lock_path),
        "pid": pid,
        "created": created,
        "age_seconds": round(age_seconds, 2),
        "stale": stale,
        "reason": reason,
    }


@contextmanager
def acquire_lock(
    lock_path: Path,
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    stale_ttl_s: float = DEFAULT_STALE_TTL_S,
    poll_s: float = 0.05,
) -> Iterator[None]:
    """Acquire an atomic O_CREAT|O_EXCL lock, reclaiming verified stale locks."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_s
    acquired = False

    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            try:
                payload = json.dumps({"pid": os.getpid(), "created": utc_now_iso()}) + "\n"
                os.write(fd, payload.encode("utf-8"))
            finally:
                os.close(fd)
            acquired = True
            break
        except FileExistsError:
            info = inspect_lock(lock_path, stale_ttl_s=stale_ttl_s)
            if info is not None and info["stale"]:
                try:
                    lock_path.unlink(missing_ok=True)
                    continue
                except OSError:
                    pass
            if time.monotonic() >= deadline:
                raise IpdError(
                    "LOCK_TIMEOUT",
                    f"Timed out waiting for {to_posix(lock_path)}",
                    EXIT_IO,
                )
            time.sleep(poll_s)
        except OSError as exc:
            raise IpdError("FS_ERROR", f"Failed to acquire lock {to_posix(lock_path)}: {exc}", EXIT_IO) from exc

    try:
        yield
    finally:
        if acquired:
            try:
                lock_path.unlink(missing_ok=True)
            except OSError:
                pass
