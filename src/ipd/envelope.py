"""JSON envelope builders and output emitter (schema_version: 1)."""

from __future__ import annotations

import json
import sys
from typing import Any

from ipd import SCHEMA_VERSION


def success_envelope(command: str, data: dict[str, Any]) -> dict[str, Any]:
    """Build a SPEC.md schema_version 1 success envelope."""
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": True,
        "command": command,
        "data": data,
        "error": None,
    }


def error_envelope(command: str, code: str, message: str) -> dict[str, Any]:
    """Build a SPEC.md schema_version 1 error envelope."""
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": False,
        "command": command,
        "data": None,
        "error": {
            "code": code,
            "message": message,
        },
    }


def emit_output(envelope: dict[str, Any], *, as_json: bool) -> None:
    """Emit either a single JSON object on stdout or concise human text."""
    if as_json:
        sys.stdout.write(json.dumps(envelope, indent=2) + "\n")
        sys.stdout.flush()
        return

    if envelope["ok"]:
        sys.stdout.write(json.dumps(envelope["data"], indent=2) + "\n")
        sys.stdout.flush()
    else:
        err = envelope["error"] or {}
        sys.stderr.write(f"ERROR [{err.get('code', 'UNKNOWN')}]: {err.get('message', '')}\n")
        sys.stderr.flush()
