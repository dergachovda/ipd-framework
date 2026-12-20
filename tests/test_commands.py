"""Unit tests for split, close --force, dry-run, cycle detection, and update."""

from __future__ import annotations

import json
import urllib.error
from pathlib import Path

import pytest

from ipd.commands.close_cmd import run_close
from ipd.commands.init_cmd import run_init
from ipd.commands.next_id_cmd import run_next_id
from ipd.commands.plan_cmd import run_plan
from ipd.commands.set_status_cmd import run_set_status
from ipd.commands.split_cmd import run_split
from ipd.commands.sync_cmd import run_sync
from ipd.commands.update_cmd import run_update
from ipd.errors import EXIT_CONFLICT, EXIT_NETWORK, IpdError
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

    path_a = tmp_path / ".ipd/ideas/0001-node-a.md"
    meta_a, body_a = parse_frontmatter(path_a.read_text(encoding="utf-8"))
    meta_a["children"] = ["0002"]
    path_a.write_text(dump_frontmatter(meta_a, body_a), encoding="utf-8")

    path_b = tmp_path / ".ipd/ideas/0002-node-b.md"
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
    assert not (tmp_path / ".ipd/ideas/0001-dry-item.md").exists()
    assert read_next_id(tmp_path) == "0001"

    run_next_id(tmp_path, slug="real-item", title="Real item")
    run_plan(tmp_path, item_id="0001", dry_run=True)
    assert not (tmp_path / ".ipd/plans/0001-real-item.md").exists()

    run_split(tmp_path, parent_id="0001", child_specs=["c1:Child 1"], dry_run=True)
    assert not (tmp_path / ".ipd/ideas/0002-c1.md").exists()
    assert read_next_id(tmp_path) == "0002"

    run_set_status(tmp_path, item_id="0001", status="dropped", dry_run=True)
    meta, _ = parse_frontmatter((tmp_path / ".ipd/ideas/0001-real-item.md").read_text(encoding="utf-8"))
    assert meta["status"] == "idea"

    run_close(tmp_path, item_id="0001", title="Dry ADR", dry_run=True)
    assert not (tmp_path / "docs/adr/0001-real-item.md").exists()


def test_update_network_error_and_harness_refresh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def _fail_urlopen(*_args: object, **_kwargs: object) -> object:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr("urllib.request.urlopen", _fail_urlopen)
    with pytest.raises(IpdError) as exc_info:
        run_update(tmp_path, check=True)
    assert exc_info.value.code == "RELEASE_FETCH_FAILED"
    assert exc_info.value.exit_code == EXIT_NETWORK

    # Mock release response + harnesses.json
    class _FakeResp:
        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps({"tag_name": "v2.0.0"}).encode("utf-8")

    monkeypatch.setattr("urllib.request.urlopen", lambda *_a, **_kw: _FakeResp())

    src_skill = tmp_path / "src_skill"
    src_skill.mkdir()
    (src_skill / "SKILL.md").write_text("# ipd\n", encoding="utf-8")
    dst_skill = tmp_path / "installed_skill"

    harnesses_cfg = tmp_path / "harnesses.json"
    harnesses_cfg.write_text(
        json.dumps({"harnesses": [{"name": "copilot", "source": str(src_skill), "target": str(dst_skill)}]}),
        encoding="utf-8",
    )
    monkeypatch.setenv("IPD_HARNESSES_CONFIG", str(harnesses_cfg))

    res = run_update(tmp_path)
    assert res["latest_version"] == "v2.0.0"
    assert res["update_available"] is True
    assert len(res["refreshed_harnesses"]) == 1
    assert (dst_skill / "SKILL.md").exists()
