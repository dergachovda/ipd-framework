"""Tests for bundled skill materialization, harness linking, ~/.ipd/harnesses.json, and 'ipd harnesses'."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ipd import __version__
from ipd.cli import main as cli_main
from ipd.frontmatter import parse_frontmatter
from ipd.harnesses import (
    LEGACY_V1_SKILLS,
    default_bin_dir,
    default_harnesses_config_path,
    default_ipd_home,
    default_skill_store_dir,
    default_tool_dir,
    default_version_file,
    main as harnesses_main,
    register_and_install_harnesses,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_default_harnesses_config_path_and_env_override(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("IPD_HARNESSES_CONFIG", raising=False)
    assert default_ipd_home(home=tmp_path) == tmp_path / ".ipd"
    assert default_tool_dir(home=tmp_path) == tmp_path / ".ipd" / "tool"
    assert default_bin_dir(home=tmp_path) == tmp_path / ".ipd" / "bin"
    assert default_version_file(home=tmp_path) == tmp_path / ".ipd" / "VERSION"
    assert default_harnesses_config_path(home=tmp_path) == tmp_path / ".ipd" / "harnesses.json"
    assert default_skill_store_dir(home=tmp_path) == tmp_path / ".ipd" / "skills" / "ipd"

    custom = tmp_path / "custom" / "harnesses.json"
    monkeypatch.setenv("IPD_HARNESSES_CONFIG", str(custom))
    assert default_harnesses_config_path(home=tmp_path) == custom


def test_register_and_install_bundled_skill_cleans_legacy_and_preserves_custom(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("IPD_HARNESSES_CONFIG", raising=False)
    home = tmp_path / "home"
    custom_source = tmp_path / "custom-skill"
    custom_source.mkdir()
    (custom_source / "SKILL.md").write_text("# custom\n", encoding="utf-8")

    # Pre-seed legacy v1 skill directories in Copilot and Claude
    for skills_dir in (home / ".copilot" / "skills", home / ".claude" / "skills"):
        for legacy in LEGACY_V1_SKILLS:
            legacy_dir = skills_dir / legacy
            legacy_dir.mkdir(parents=True)
            (legacy_dir / "SKILL.md").write_text("# legacy\n", encoding="utf-8")

    # Pre-seed custom harness entry in ~/.ipd/harnesses.json
    cfg_path = home / ".ipd" / "harnesses.json"
    cfg_path.parent.mkdir(parents=True)
    cfg_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "harnesses": [
                    {"name": "custom-ide", "source": str(custom_source), "target": str(home / ".custom" / "ipd")}
                ],
            }
        ),
        encoding="utf-8",
    )

    # Dry-run should not mutate disk
    dry = register_and_install_harnesses(home=home, dry_run=True)
    assert dry["dry_run"] is True
    assert dry["version"] == __version__
    assert not (home / ".ipd" / "VERSION").exists()
    assert not (home / ".ipd" / "skills" / "ipd").exists()
    assert not (home / ".copilot" / "skills" / "ipd").exists()
    assert (home / ".copilot" / "skills" / "init-ipd").exists()

    # Real run materializes ~/.ipd/skills/ipd, writes ~/.ipd/VERSION, installs all 3 harnesses, removes legacy v1 skills
    res = register_and_install_harnesses(home=home)
    assert res["dry_run"] is False
    assert res["version"] == __version__
    assert (home / ".ipd" / "VERSION").read_text(encoding="utf-8").strip() == __version__
    assert (home / ".ipd" / "skills" / "ipd" / "SKILL.md").exists()
    assert len(res["installed"]) == 3
    assert len(res["removed_legacy"]) == 6
    assert (home / ".copilot" / "skills" / "ipd" / "SKILL.md").exists()
    assert (home / ".claude" / "skills" / "ipd" / "SKILL.md").exists()
    assert (home / ".gemini" / "config" / "skills" / "ipd" / "SKILL.md").exists()
    for legacy in LEGACY_V1_SKILLS:
        assert not (home / ".copilot" / "skills" / legacy).exists()
        assert not (home / ".claude" / "skills" / legacy).exists()

    saved = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert saved["schema_version"] == 1
    names = [entry["name"] for entry in saved["harnesses"]]
    assert names == ["custom-ide", "copilot", "claude", "antigravity"]
    expected_store = (home / ".ipd" / "skills" / "ipd").resolve().as_posix()
    for entry in saved["harnesses"]:
        assert "\\" not in entry["source"]
        assert "\\" not in entry["target"]
        if entry["name"] != "custom-ide":
            assert entry["source"] == expected_store
            assert str(REPO_ROOT).replace("\\", "/") not in entry["source"]


def test_refresh_only_migrates_legacy_local_repo_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("IPD_HARNESSES_CONFIG", raising=False)
    home = tmp_path / "home"
    custom_src = tmp_path / "custom_src"
    custom_src.mkdir()
    (custom_src / "SKILL.md").write_text("# custom\n", encoding="utf-8")

    cfg_path = home / ".ipd" / "harnesses.json"
    cfg_path.parent.mkdir(parents=True)
    cfg_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "harnesses": [
                    {
                        "name": "copilot",
                        "source": "/old/deleted/repo/src/skills/ipd",
                        "target": str(home / ".copilot" / "skills" / "ipd"),
                    },
                    {
                        "name": "custom-ide",
                        "source": str(custom_src),
                        "target": str(home / ".custom" / "ipd"),
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    refreshed = register_and_install_harnesses(home=home, refresh_only=True)
    assert refreshed["refresh_only"] is True
    assert refreshed["version"] == __version__
    assert (home / ".ipd" / "VERSION").read_text(encoding="utf-8").strip() == __version__
    assert [entry["name"] for entry in refreshed["installed"]] == ["copilot", "custom-ide"]

    expected_store = (home / ".ipd" / "skills" / "ipd").resolve().as_posix()
    saved = json.loads(cfg_path.read_text(encoding="utf-8"))
    by_name = {entry["name"]: entry for entry in saved["harnesses"]}
    assert by_name["copilot"]["source"] == expected_store
    assert by_name["custom-ide"]["source"] == custom_src.resolve().as_posix()
    assert (home / ".copilot" / "skills" / "ipd" / "SKILL.md").exists()
    assert (home / ".custom" / "ipd" / "SKILL.md").exists()


def test_harnesses_cli_and_module_entrypoint(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("IPD_HARNESSES_CONFIG", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))

    rc = harnesses_main(["--harnesses", "copilot,antigravity", "--json"])
    assert rc == 0
    envelope = json.loads(capsys.readouterr().out)
    assert envelope["ok"] is True
    assert envelope["command"] == "harnesses"
    assert [h["name"] for h in envelope["data"]["installed"]] == ["copilot", "antigravity"]
    assert (tmp_path / ".ipd" / "skills" / "ipd" / "SKILL.md").exists()
    assert (tmp_path / ".ipd" / "harnesses.json").exists()

    rc2 = cli_main(["harnesses", "--refresh-only", "--json"])
    assert rc2 == 0
    envelope2 = json.loads(capsys.readouterr().out)
    assert envelope2["ok"] is True
    assert envelope2["data"]["refresh_only"] is True


def test_thin_skill_bundled_and_legacy_skills_removed() -> None:
    skill_md = REPO_ROOT / "src" / "ipd" / "assets" / "skills" / "ipd" / "SKILL.md"
    assert skill_md.is_file()
    meta, body = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
    assert meta["name"] == "ipd"
    assert "description" in meta and meta["description"]
    non_empty_lines = [line for line in body.splitlines() if line.strip()]
    assert 3 <= len(non_empty_lines) <= 10

    assert not (REPO_ROOT / "src" / "skills").exists()


def test_install_ps1_no_bom_ascii_and_parses_cleanly() -> None:
    install_ps1 = REPO_ROOT / "install.ps1"
    raw = install_ps1.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "install.ps1 must not have a UTF-8 BOM (breaks irm ... | iex in PS 5.1)"
    text = raw.decode("ascii")
    assert "function Invoke-Native" in text

    if sys.platform == "win32" and shutil.which("powershell"):
        parse_cmd = (
            "$errors = $null; $tokens = $null; "
            f"$content = [System.IO.File]::ReadAllText('{install_ps1}'); "
            "[void][System.Management.Automation.Language.Parser]::ParseInput($content, [ref]$tokens, [ref]$errors); "
            "if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Error $_.Message }; exit 1 }"
        )
        parsed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", parse_cmd],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert parsed.returncode == 0, parsed.stderr or parsed.stdout

        help_file = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(install_ps1), "-Help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert help_file.returncode == 0, help_file.stderr
        assert "Usage: install.ps1" in help_file.stdout

        iex_cmd = (
            f"$content = [System.IO.File]::ReadAllText('{install_ps1}'); "
            "& ([scriptblock]::Create($content)) -Help"
        )
        help_iex = subprocess.run(
            ["powershell", "-NoProfile", "-Command", iex_cmd],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert help_iex.returncode == 0, help_iex.stderr
        assert "Usage: install.ps1" in help_iex.stdout


def test_install_sh_shebang_no_bom_and_syntax() -> None:
    install_sh = REPO_ROOT / "install.sh"
    raw = install_sh.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "install.sh must not have a UTF-8 BOM"
    assert raw.startswith(b"#!/usr/bin/env bash"), "install.sh must start with bash shebang"

    if sys.platform != "win32" and shutil.which("bash"):
        assert b"\r\n" not in raw, "install.sh must use LF line endings on Unix"

        syntax = subprocess.run(
            ["bash", "-n", str(install_sh)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert syntax.returncode == 0, syntax.stderr

        help_res = subprocess.run(
            ["bash", str(install_sh), "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert help_res.returncode == 0, help_res.stderr
        assert "Usage: install.sh" in help_res.stdout
