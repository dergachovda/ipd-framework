"""Tests for harness registration, skill linking, ~/.ipd/harnesses.json, and thin SKILL.md."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ipd.commands.update_cmd import run_update
from ipd.frontmatter import parse_frontmatter
from ipd.harnesses import (
    LEGACY_V1_SKILLS,
    default_harnesses_config_path,
    main as harnesses_main,
    register_and_install_harnesses,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_default_harnesses_config_path_and_env_override(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("IPD_HARNESSES_CONFIG", raising=False)
    assert default_harnesses_config_path(home=tmp_path) == tmp_path / ".ipd" / "harnesses.json"

    custom = tmp_path / "custom" / "harnesses.json"
    monkeypatch.setenv("IPD_HARNESSES_CONFIG", str(custom))
    assert default_harnesses_config_path(home=tmp_path) == custom


def test_register_and_install_harnesses_cleans_legacy_and_preserves_custom(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("IPD_HARNESSES_CONFIG", raising=False)
    home = tmp_path / "home"
    source = REPO_ROOT / "src" / "skills" / "ipd"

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
                    {"name": "custom-ide", "source": str(source), "target": str(home / ".custom" / "ipd")}
                ],
            }
        ),
        encoding="utf-8",
    )

    # Dry-run should not mutate disk
    dry = register_and_install_harnesses(source, home=home, dry_run=True)
    assert dry["dry_run"] is True
    assert not (home / ".copilot" / "skills" / "ipd").exists()
    assert (home / ".copilot" / "skills" / "init-ipd").exists()

    # Real run installs all 3 harnesses, removes legacy v1 skills, and merges harnesses.json
    res = register_and_install_harnesses(source, home=home)
    assert res["dry_run"] is False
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
    for entry in saved["harnesses"]:
        assert "\\" not in entry["source"]
        assert "\\" not in entry["target"]


def test_harnesses_cli_entrypoint_and_run_update_reads_home_ipd(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("IPD_HARNESSES_CONFIG", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    source = REPO_ROOT / "src" / "skills" / "ipd"

    rc = harnesses_main(["--source", str(source), "--harnesses", "copilot,antigravity", "--json"])
    assert rc == 0
    envelope = json.loads(capsys.readouterr().out)
    assert envelope["ok"] is True
    assert envelope["command"] == "harnesses"
    assert [h["name"] for h in envelope["data"]["installed"]] == ["copilot", "antigravity"]
    assert (tmp_path / ".ipd" / "harnesses.json").exists()

    class _FakeResp:
        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps({"tag_name": "v2.0.0"}).encode("utf-8")

    monkeypatch.setattr("urllib.request.urlopen", lambda *_a, **_kw: _FakeResp())
    update_res = run_update(tmp_path)
    assert [h["name"] for h in update_res["refreshed_harnesses"]] == ["copilot", "antigravity"]


def test_thin_skill_and_legacy_skills_removed() -> None:
    skill_md = REPO_ROOT / "src" / "skills" / "ipd" / "SKILL.md"
    assert skill_md.is_file()
    meta, body = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
    assert meta["name"] == "ipd"
    assert "description" in meta and meta["description"]
    non_empty_lines = [line for line in body.splitlines() if line.strip()]
    assert 3 <= len(non_empty_lines) <= 10

    for legacy in LEGACY_V1_SKILLS:
        assert not (REPO_ROOT / "src" / "skills" / legacy).exists()
