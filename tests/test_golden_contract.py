"""Golden contract test runner executing 'ipd' strictly as a black-box subprocess."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"
FIXTURE_FILES = sorted(FIXTURES_DIR.glob("*.json"))


def _resolve_ipd_cmd() -> list[str]:
    override = os.environ.get("IPD_BIN", "").strip()
    if override:
        return shlex.split(override, posix=(os.name != "nt"))
    return [sys.executable, "-m", "ipd"]


def _assert_subset(expected: Any, actual: Any, path: str = "$") -> None:
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path}: expected dict, got {type(actual).__name__}"
        for key, exp_val in expected.items():
            assert key in actual, f"{path}: missing key '{key}' in {actual}"
            _assert_subset(exp_val, actual[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert isinstance(actual, list), f"{path}: expected list, got {type(actual).__name__}"
        assert len(actual) == len(expected), f"{path}: expected len {len(expected)}, got {len(actual)} ({actual})"
        for idx, (exp_item, act_item) in enumerate(zip(expected, actual)):
            _assert_subset(exp_item, act_item, f"{path}[{idx}]")
    else:
        assert actual == expected, f"{path}: expected {expected!r}, got {actual!r}"


@pytest.mark.parametrize("fixture_path", FIXTURE_FILES, ids=[p.stem for p in FIXTURE_FILES])
def test_golden_contract(fixture_path: Path, tmp_path: Path) -> None:
    spec = json.loads(fixture_path.read_text(encoding="utf-8"))
    setup = spec.get("setup", {})

    if setup.get("git"):
        (tmp_path / ".git" / "info").mkdir(parents=True, exist_ok=True)

    for rel, content in setup.get("files", {}).items():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    if setup.get("stale_lock"):
        lock_path = tmp_path / ".ipd" / "nextid.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path.write_text(
            json.dumps({"pid": 999999, "created": "2020-01-01T00:00:00Z"}) + "\n",
            encoding="utf-8",
        )

    base_cmd = _resolve_ipd_cmd()

    for idx, step in enumerate(spec["steps"]):
        for rel, content in step.get("write_files", {}).items():
            target = tmp_path / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        args = step["args"]
        proc = subprocess.run(
            [*base_cmd, *args],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

        assert proc.returncode == step["expect_exit"], (
            f"step {idx} ({args}) exit {proc.returncode} != {step['expect_exit']}\n"
            f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )

        if "--json" in args:
            parsed = json.loads(proc.stdout)
            assert isinstance(parsed, dict), f"step {idx}: stdout must be a single JSON object"
            if "expect_json" in step:
                _assert_subset(step["expect_json"], parsed, f"step[{idx}].stdout")

        for rel in step.get("expect_files_exist", []):
            assert (tmp_path / rel).exists(), f"step {idx}: expected '{rel}' to exist"

        for rel in step.get("expect_files_absent", []):
            assert not (tmp_path / rel).exists(), f"step {idx}: expected '{rel}' to be absent"

        for rel, needle in step.get("expect_file_contains", {}).items():
            content = (tmp_path / rel).read_text(encoding="utf-8")
            assert needle in content, f"step {idx}: expected {needle!r} in '{rel}'"

        for rel, needle in step.get("expect_file_not_contains", {}).items():
            content = (tmp_path / rel).read_text(encoding="utf-8")
            assert needle not in content, f"step {idx}: unexpected {needle!r} in '{rel}'"

        for rel, expected_json in step.get("expect_json_files", {}).items():
            actual_json = json.loads((tmp_path / rel).read_text(encoding="utf-8"))
            _assert_subset(expected_json, actual_json, f"step[{idx}].file[{rel}]")
