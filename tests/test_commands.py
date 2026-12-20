"""Unit tests for split, close --force, dry-run, cycle detection, and update."""

from __future__ import annotations

import json
import urllib.error
from pathlib import Path

import pytest

from ipd.cli import main
from ipd.commands.close_cmd import run_close
from ipd.commands.doctor_cmd import run_doctor
from ipd.commands.init_cmd import run_init
from ipd.commands.migrate_cmd import run_migrate
from ipd.commands.next_id_cmd import run_next_id
from ipd.commands.plan_cmd import run_plan
from ipd.commands.search_cmd import run_search
from ipd.commands.set_status_cmd import run_set_status
from ipd.commands.split_cmd import run_split
from ipd.commands.sync_cmd import run_sync
from ipd.commands.update_cmd import run_update
from ipd.commands.version_cmd import run_version
from ipd.errors import EXIT_CONFLICT, EXIT_NETWORK, EXIT_OK, IpdError
from ipd.frontmatter import dump_frontmatter, parse_frontmatter
from ipd.store import read_next_id


def test_split_upfront_validation_burns_no_ids(tmp_path: Path) -> None:
    run_init(tmp_path, no_git=True)
    run_next_id(tmp_path, slug="parent-item", title="Parent item")
    assert read_next_id(tmp_path) == "0002"

    # Duplicate slug in batch fails before touching nextid
    with pytest.raises(IpdError) as exc_info:
        run_split(tmp_path, parent_id="0001", child_specs=["dup:One", "dup:Two"])
    assert exc_info.value.exit_code == EXIT_CONFLICT
    assert read_next_id(tmp_path) == "0002"

    # Invalid slug in batch fails before touching nextid
    with pytest.raises(IpdError):
        run_split(tmp_path, parent_id="0001", child_specs=["Bad_Slug:One"])
    assert read_next_id(tmp_path) == "0002"


def test_split_from_json_recursive_and_force_close(tmp_path: Path) -> None:
    run_init(tmp_path, no_git=True)
    run_next_id(tmp_path, slug="epic", title="Epic")

    batch_file = tmp_path / "children.json"
    batch_file.write_text(
        json.dumps({"children": [{"slug": "sub-a", "title": "Sub A", "tags": ["core"]}]}),
        encoding="utf-8",
    )
    res = run_split(tmp_path, parent_id="0001", from_json=str(batch_file))
    assert res["children"][0]["id"] == "0002"

    # Recursive split on child 0002
    res2 = run_split(tmp_path, parent_id="0002", child_specs=["leaf:Leaf"])
    assert res2["children"][0]["id"] == "0003"
    assert res2["children"][0]["parent"] == "0002"

    # --force overrides OPEN_CHILDREN on parent
    closed = run_close(tmp_path, item_id="0001", title="Force close epic", force=True)
    assert closed["forced"] is True
    assert (tmp_path / "docs/adr/0001-epic.md").exists()


def test_cycle_detection_on_sync(tmp_path: Path) -> None:
    run_init(tmp_path, no_git=True)
    run_next_id(tmp_path, slug="node-a", title="Node A")
    run_next_id(tmp_path, slug="node-b", title="Node B")

    path_a = tmp_path / ".ipd/10_ideas/0001-node-a.md"
    meta_a, body_a = parse_frontmatter(path_a.read_text(encoding="utf-8"))
    meta_a["children"] = ["0002"]
    path_a.write_text(dump_frontmatter(meta_a, body_a), encoding="utf-8")

    path_b = tmp_path / ".ipd/10_ideas/0002-node-b.md"
    meta_b, body_b = parse_frontmatter(path_b.read_text(encoding="utf-8"))
    meta_b["children"] = ["0001"]
    path_b.write_text(dump_frontmatter(meta_b, body_b), encoding="utf-8")

    with pytest.raises(IpdError) as exc_info:
        run_sync(tmp_path)
    assert exc_info.value.code == "CYCLE_DETECTED"
    assert exc_info.value.exit_code == EXIT_CONFLICT


def test_dry_run_non_mutation(tmp_path: Path) -> None:
    run_init(tmp_path, no_git=True)
    preview_next = run_next_id(tmp_path, slug="dry-item", title="Dry item", dry_run=True)
    assert preview_next["dry_run"] is True
    assert not (tmp_path / ".ipd/10_ideas/0001-dry-item.md").exists()
    assert read_next_id(tmp_path) == "0001"

    run_next_id(tmp_path, slug="real-item", title="Real item")
    run_plan(tmp_path, item_id="0001", dry_run=True)
    assert not (tmp_path / ".ipd/20_plans/0001-real-item.md").exists()

    run_split(tmp_path, parent_id="0001", child_specs=["c1:Child 1"], dry_run=True)
    assert not (tmp_path / ".ipd/10_ideas/0002-c1.md").exists()
    assert read_next_id(tmp_path) == "0002"

    run_set_status(tmp_path, item_id="0001", status="dropped", dry_run=True)
    meta, _ = parse_frontmatter((tmp_path / ".ipd/10_ideas/0001-real-item.md").read_text(encoding="utf-8"))
    assert meta["status"] == "idea"

    run_close(tmp_path, item_id="0001", title="Dry ADR", dry_run=True)
    assert not (tmp_path / "docs/adr/0001-real-item.md").exists()


def test_update_network_error_semver_upgrade_and_harness_refresh(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _fail_urlopen(*_args: object, **_kwargs: object) -> object:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr("urllib.request.urlopen", _fail_urlopen)
    with pytest.raises(IpdError) as exc_info:
        run_update(tmp_path, check=True)
    assert exc_info.value.code == "RELEASE_FETCH_FAILED"
    assert exc_info.value.exit_code == EXIT_NETWORK

    # Pre-seed harnesses.json with a legacy local-repo path and a dirty git dir
    (tmp_path / ".git").mkdir()
    (tmp_path / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")

    home = tmp_path / "home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    harnesses_cfg = home / ".ipd" / "harnesses.json"
    harnesses_cfg.parent.mkdir(parents=True)
    harnesses_cfg.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "harnesses": [
                    {
                        "name": "copilot",
                        "source": "/old/repo/src/skills/ipd",
                        "target": str(home / ".copilot" / "skills" / "ipd"),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("IPD_HARNESSES_CONFIG", str(harnesses_cfg))

    class _FakeResp:
        def __init__(self, payload: object) -> None:
            self._payload = payload

        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps(self._payload).encode("utf-8")

    # Older release v0.3.1 vs current 2.0.0 must NOT report update_available or upgrade CLI
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *_a, **_kw: _FakeResp({"tag_name": "v0.3.1", "prerelease": False, "assets": []}),
    )
    older_res = run_update(tmp_path)
    assert older_res["latest_version"] == "v0.3.1"
    assert older_res["update_available"] is False
    assert older_res["upgraded"] is False
    assert older_res["install_target"] == "git+https://github.com/dergachovda/ipd-framework.git@v0.3.1"
    assert older_res["refreshed_harnesses"][0]["source"] == (home / ".ipd" / "skills" / "ipd").resolve().as_posix()

    # Newer release with attached .whl asset triggers uv tool install --force (mocked)
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *_a, **_kw: _FakeResp(
            {
                "tag_name": "v2.1.0",
                "prerelease": False,
                "assets": [
                    {
                        "name": "ipd_framework-2.1.0-py3-none-any.whl",
                        "browser_download_url": "https://example.test/ipd_framework-2.1.0-py3-none-any.whl",
                    }
                ],
            }
        ),
    )
    upgraded_targets: list[str] = []
    monkeypatch.setattr("ipd.commands.update_cmd._upgrade_cli_package", lambda target: upgraded_targets.append(target))
    monkeypatch.setattr("shutil.which", lambda _name: None)

    res = run_update(tmp_path)
    assert res["latest_version"] == "v2.1.0"
    assert res["update_available"] is True
    assert res["upgraded"] is True
    assert res["install_target"] == "https://example.test/ipd_framework-2.1.0-py3-none-any.whl"
    assert upgraded_targets == ["https://example.test/ipd_framework-2.1.0-py3-none-any.whl"]
    assert (home / ".copilot" / "skills" / "ipd" / "SKILL.md").exists()


def test_update_windows_locked_executable_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os
    import subprocess
    from ipd.commands.update_cmd import _upgrade_cli_package

    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr("shutil.which", lambda _name: "uv")
    captured_env: dict[str, str] = {}

    def _fake_run(*_args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        env = kwargs.get("env")
        if isinstance(env, dict):
            captured_env.update(env)
        return subprocess.CompletedProcess(
            args=["uv"],
            returncode=1,
            stdout="",
            stderr="error: failed to replace ipd.exe (Access is denied. os error 5)",
        )

    monkeypatch.setattr("subprocess.run", _fake_run)
    monkeypatch.delenv("MSYSTEM", raising=False)
    with pytest.raises(IpdError) as exc_info:
        _upgrade_cli_package("https://example.test/ipd_framework-2.1.0-py3-none-any.whl")
    assert exc_info.value.code == "CLI_UPGRADE_LOCKED"
    assert "uv tool install --force" in exc_info.value.message
    if os.name == "nt":
        assert "$env:UV_TOOL_BIN_DIR" in exc_info.value.message
    assert captured_env.get("UV_TOOL_DIR") == str(tmp_path / ".ipd" / "tool")
    assert captured_env.get("UV_TOOL_BIN_DIR") == str(tmp_path / ".ipd" / "bin")

    monkeypatch.setenv("MSYSTEM", "MINGW64")
    with pytest.raises(IpdError) as exc_bash:
        _upgrade_cli_package("https://example.test/ipd_framework-2.1.0-py3-none-any.whl")
    assert exc_bash.value.code == "CLI_UPGRADE_LOCKED"
    assert "UV_TOOL_BIN_DIR=" in exc_bash.value.message
    assert "$env:UV_TOOL_BIN_DIR" not in exc_bash.value.message


def test_doctor_diagnostics_cover_uninitialized_invalid_and_stale(tmp_path: Path) -> None:
    uninit = run_doctor(tmp_path)
    assert uninit["healthy"] is False
    assert uninit["ipd_ok"] is False
    assert uninit["project_ok"] is False

    (tmp_path / ".git" / "info").mkdir(parents=True)
    run_init(tmp_path, agents=True, spec=True, readme=True, adr=True)
    healthy = run_doctor(tmp_path)
    assert healthy["healthy"] is True
    assert healthy["issues"] == []

    # Invalid AGENTS.md (no heading), drifted log, stale lock, missing .git/info/exclude
    (tmp_path / "AGENTS.md").write_text("no heading here\n", encoding="utf-8")
    (tmp_path / "SPEC.md").write_text("", encoding="utf-8")
    (tmp_path / ".ipd" / "log.md").write_text("# Drifted\n", encoding="utf-8")
    (tmp_path / ".ipd" / "nextid.lock").write_text(
        json.dumps({"pid": 999999, "created": "2020-01-01T00:00:00Z"}) + "\n",
        encoding="utf-8",
    )
    (tmp_path / ".git" / "info" / "exclude").unlink()

    broken = run_doctor(tmp_path)
    assert broken["healthy"] is False
    assert broken["ipd_ok"] is False
    assert broken["project_ok"] is False
    issue_names = {i["name"] for i in broken["issues"]}
    assert {"ipd.index", "ipd.locks", "ipd.git_ignore", "project.agents", "project.spec"} <= issue_names


def test_version_offline_and_check(monkeypatch: pytest.MonkeyPatch) -> None:
    offline = run_version(check=False)
    assert offline["schema_version"] == 1
    assert "version" in offline

    def _fail_urlopen(*_args: object, **_kwargs: object) -> object:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr("urllib.request.urlopen", _fail_urlopen)
    with pytest.raises(IpdError) as exc_info:
        run_version(check=True)
    assert exc_info.value.exit_code == EXIT_NETWORK

    class _FakeResp:
        def __init__(self, payload: object) -> None:
            self._payload = payload

        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps(self._payload).encode("utf-8")

    # Older release v0.3.1 or pre-release v2.0-rc1 vs 2.0.0 must be False
    monkeypatch.setattr("urllib.request.urlopen", lambda *_a, **_kw: _FakeResp({"tag_name": "v0.3.1"}))
    older = run_version(check=True)
    assert older["latest_version"] == "v0.3.1"
    assert older["update_available"] is False

    monkeypatch.setattr("urllib.request.urlopen", lambda *_a, **_kw: _FakeResp({"tag_name": "v2.0-rc1"}))
    rc_older = run_version(check=True)
    assert rc_older["update_available"] is False

    # --pre selects highest non-draft release from list
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *_a, **_kw: _FakeResp(
            [
                {"tag_name": "v2.2.0-draft", "draft": True, "prerelease": True},
                {"tag_name": "v2.1.0-rc1", "draft": False, "prerelease": True},
                {"tag_name": "v0.3.1", "draft": False, "prerelease": False},
            ]
        ),
    )
    checked_pre = run_version(check=True, pre=True)
    assert checked_pre["latest_version"] == "v2.1.0-rc1"
    assert checked_pre["prerelease"] is True
    assert checked_pre["update_available"] is True


def test_init_docs_flag_conflict_and_cli_help_version(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    res = run_init(tmp_path, no_git=True, docs=True)
    assert (tmp_path / "docs").is_dir()
    assert not (tmp_path / "docs/adr").exists()
    assert "docs" in res["created"]

    with pytest.raises(IpdError) as exc_info:
        run_init(tmp_path, local=True, committed=True)
    assert exc_info.value.exit_code == EXIT_CONFLICT

    with pytest.raises(SystemExit) as ver_exit:
        main(["-v"])
    assert ver_exit.value.code == 0

    assert main(["help"]) == EXIT_OK
    out = capsys.readouterr().out
    assert "doctor" in out and "version" in out

    assert main(["help", "unknown"]) == EXIT_CONFLICT


def test_adr_index_and_agents_refs_across_init_sync_close_doctor(tmp_path: Path) -> None:
    (tmp_path / ".git" / "info").mkdir(parents=True)
    run_init(tmp_path, agents=True, spec=True, readme=True, adr=True)

    agents_text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "ipd" not in agents_text.lower()
    assert "SPEC.md" in agents_text
    assert "docs/adr/index.md" in agents_text

    adr_index_path = tmp_path / "docs/adr/index.md"
    assert adr_index_path.is_file()
    adr_index_text = adr_index_path.read_text(encoding="utf-8")
    assert "ipd" not in adr_index_text.lower()
    assert "# Architecture Decision Records" in adr_index_text

    # Close two items (second supersedes first) and verify docs/adr/index.md updates
    run_next_id(tmp_path, slug="first-adr", title="First ADR")
    run_close(tmp_path, item_id="0001", title="First Decision", spec_impact="minor")
    run_next_id(tmp_path, slug="second-adr", title="Second ADR")
    run_close(tmp_path, item_id="0002", title="Second Decision", supersedes="0001", spec_impact="breaking")

    updated_index = adr_index_path.read_text(encoding="utf-8")
    assert "| 0001 | superseded | First Decision | minor | [0001-first-adr.md](0001-first-adr.md) |" in updated_index
    assert "| 0002 | accepted | Second Decision | breaking | [0002-second-adr.md](0002-second-adr.md) |" in updated_index

    # Hand-editing docs/adr/index.md triggers DRIFT_DETECTED and doctor project.adr_index (project_ok=False, ipd_ok=True)
    adr_index_path.write_text("# Manually edited\n", encoding="utf-8")
    with pytest.raises(IpdError) as drift_exc:
        run_sync(tmp_path, check=True)
    assert drift_exc.value.code == "DRIFT_DETECTED"

    drifted_doc = run_doctor(tmp_path)
    assert drifted_doc["healthy"] is False
    assert drifted_doc["ipd_ok"] is True
    assert drifted_doc["project_ok"] is False
    assert "project.adr_index" in {i["name"] for i in drifted_doc["issues"]}

    # Deleting docs/adr/index.md also triggers project.adr_index, and init --adr restores it
    adr_index_path.unlink()
    missing_doc = run_doctor(tmp_path)
    assert "project.adr_index" in {i["name"] for i in missing_doc["issues"]}
    run_init(tmp_path, adr=True)
    assert adr_index_path.is_file()
    assert run_doctor(tmp_path)["healthy"] is True

    # AGENTS.md missing SPEC.md or docs/adr triggers project.agents_refs
    (tmp_path / "AGENTS.md").write_text("# Custom Agents\n\nNo doc links yet.\n", encoding="utf-8")
    missing_refs_doc = run_doctor(tmp_path)
    assert missing_refs_doc["healthy"] is False
    assert missing_refs_doc["ipd_ok"] is True
    assert missing_refs_doc["project_ok"] is False
    assert "project.agents_refs" in {i["name"] for i in missing_refs_doc["issues"]}

    (tmp_path / "AGENTS.md").write_text("# Custom Agents\n\nSee SPEC.md and docs/adr/index.md.\n", encoding="utf-8")
    assert run_doctor(tmp_path)["healthy"] is True

    # Custom --adr-dir links correctly in AGENTS.md and creates <adr_dir>/index.md
    custom_repo = tmp_path / "custom_repo"
    custom_repo.mkdir()
    run_init(custom_repo, no_git=True, adr_dir="architecture/decisions", agents=True, spec=True, readme=True, adr=True)
    custom_agents = (custom_repo / "AGENTS.md").read_text(encoding="utf-8")
    assert "architecture/decisions/index.md" in custom_agents
    assert (custom_repo / "architecture/decisions/index.md").is_file()
    assert run_doctor(custom_repo)["healthy"] is True


def test_legacy_layout_backward_compat_migrate_conflict_and_decisions_drift(tmp_path: Path) -> None:
    (tmp_path / ".ipd" / "ideas").mkdir(parents=True)
    (tmp_path / ".ipd" / "plans").mkdir(parents=True)
    (tmp_path / ".ipd" / "config.json").write_text(
        json.dumps({"schema_version": 1, "adr_dir": "docs/adr", "storage_mode": "local"}) + "\n",
        encoding="utf-8",
    )
    (tmp_path / ".ipd" / "nextid").write_text("0001\n", encoding="utf-8")
    run_sync(tmp_path)

    # Legacy repo supports next-id + plan in .ipd/ideas and .ipd/plans
    created = run_next_id(tmp_path, slug="old-way", title="Old way")
    assert created["idea_file"] == ".ipd/ideas/0001-old-way.md"
    planned = run_plan(tmp_path, item_id="0001")
    assert planned["plan_file"] == ".ipd/plans/0001-old-way.md"

    # Conflict in .ipd/10_ideas aborts migrate cleanly without mutating disk
    conflict_dir = tmp_path / ".ipd" / "10_ideas"
    conflict_dir.mkdir(parents=True)
    (conflict_dir / "0001-old-way.md").write_text("# conflict\n", encoding="utf-8")
    with pytest.raises(IpdError) as conflict_exc:
        run_migrate(tmp_path)
    assert conflict_exc.value.code == "MIGRATE_CONFLICT"
    assert (tmp_path / ".ipd" / "ideas" / "0001-old-way.md").exists()

    # Remove conflict, migrate cleanly, close item, and verify 30_decisions/index.md drift detection
    (conflict_dir / "0001-old-way.md").unlink()
    migrated = run_migrate(tmp_path)
    assert migrated["to_layout"] == "staged"
    assert (tmp_path / ".ipd" / "10_ideas" / "0001-old-way.md").exists()
    assert (tmp_path / ".ipd" / "20_plans" / "0001-old-way.md").exists()

    run_close(tmp_path, item_id="0001", title="Old way ADR")
    decisions_index = tmp_path / ".ipd" / "30_decisions" / "index.md"
    assert decisions_index.is_file()
    decisions_text = decisions_index.read_text(encoding="utf-8")
    assert "../10_ideas/0001-old-way.md" in decisions_text
    assert "../20_plans/0001-old-way.md" in decisions_text
    assert "../../docs/adr/0001-old-way.md" in decisions_text

    decisions_index.write_text("# Drifted decisions\n", encoding="utf-8")
    with pytest.raises(IpdError) as drift_exc:
        run_sync(tmp_path, check=True)
    assert drift_exc.value.code == "DRIFT_DETECTED"
    run_sync(tmp_path)
    assert "0001-old-way.md" in decisions_index.read_text(encoding="utf-8")


def test_search_include_raws_and_docs(tmp_path: Path) -> None:
    run_init(tmp_path, no_git=True)
    (tmp_path / ".ipd" / "00_raws" / "brainstorm.txt").write_text(
        "Need better stage-ordered folders\n",
        encoding="utf-8",
    )
    (tmp_path / ".ipd" / "40_docs" / "guide.md").write_text(
        "# Stage Guide\n\nDetailed documentation.\n",
        encoding="utf-8",
    )

    default_res = run_search(tmp_path, query="stage")
    assert "raws" not in default_res
    assert "docs" not in default_res
    assert default_res["total"] == 0

    raws_only = run_search(tmp_path, query="stage", include_raws=True)
    assert len(raws_only["raws"]) == 1
    assert "docs" not in raws_only
    assert raws_only["total"] == 1

    docs_only = run_search(tmp_path, query="stage", include_docs=True)
    assert len(docs_only["docs"]) == 1
    assert "raws" not in docs_only
    assert docs_only["total"] == 1

    all_res = run_search(tmp_path, query="stage", include_all=True)
    assert len(all_res["raws"]) == 1
    assert len(all_res["docs"]) == 1
    assert all_res["total"] == 2

    # Structured filters exclude freeform matches
    filtered = run_search(tmp_path, query="stage", status="idea", include_all=True)
    assert filtered["raws"] == []
    assert filtered["docs"] == []


def test_migrate_moves_legacy_raw_and_docs_even_when_staged(tmp_path: Path) -> None:
    (tmp_path / ".git" / "info").mkdir(parents=True)
    run_init(tmp_path, agents=True, spec=True, readme=True, adr=True)

    # Seed leftover .ipd/raw/ (with nested subdir) and .ipd/docs/ on an already-staged repo
    raw_nested = tmp_path / ".ipd" / "raw" / "v2"
    raw_nested.mkdir(parents=True)
    (raw_nested / "notes.md").write_text("# Raw notes\n", encoding="utf-8")
    docs_dir = tmp_path / ".ipd" / "docs"
    docs_dir.mkdir(parents=True)
    (docs_dir / "review.md").write_text("# Review\n", encoding="utf-8")

    doc_warn = run_doctor(tmp_path)
    assert doc_warn["healthy"] is False
    assert doc_warn["ipd_ok"] is False
    assert any(
        issue["name"] == "ipd.layout" and issue["fix_hint"] == "ipd migrate"
        for issue in doc_warn["issues"]
    )

    preview = run_migrate(tmp_path, dry_run=True)
    assert preview["dry_run"] is True
    assert preview["already_migrated"] is False
    assert preview["would_move"] == [
        {"from": ".ipd/raw/v2", "to": ".ipd/00_raws/v2"},
        {"from": ".ipd/docs/review.md", "to": ".ipd/40_docs/review.md"},
    ]
    assert (tmp_path / ".ipd" / "raw" / "v2" / "notes.md").exists()

    migrated = run_migrate(tmp_path)
    assert migrated["already_migrated"] is False
    assert (tmp_path / ".ipd" / "00_raws" / "v2" / "notes.md").exists()
    assert (tmp_path / ".ipd" / "40_docs" / "review.md").exists()
    assert not (tmp_path / ".ipd" / "raw").exists()
    assert not (tmp_path / ".ipd" / "docs").exists()

    doc_ok = run_doctor(tmp_path)
    assert doc_ok["healthy"] is True
    assert doc_ok["issues"] == []

    # Duplicate filename across .ipd/raw/ and .ipd/raws/ triggers MIGRATE_CONFLICT before moving
    (tmp_path / ".ipd" / "raw").mkdir()
    (tmp_path / ".ipd" / "raws").mkdir()
    (tmp_path / ".ipd" / "raw" / "dup.md").write_text("a\n", encoding="utf-8")
    (tmp_path / ".ipd" / "raws" / "dup.md").write_text("b\n", encoding="utf-8")
    with pytest.raises(IpdError) as exc_info:
        run_migrate(tmp_path)
    assert exc_info.value.code == "MIGRATE_CONFLICT"
    assert (tmp_path / ".ipd" / "raw" / "dup.md").exists()
    assert not (tmp_path / ".ipd" / "00_raws" / "dup.md").exists()
