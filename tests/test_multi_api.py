from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from openbase_coder_cli.services import multi_api, tool_binaries


def _fake_multi(tmp_path: Path, body: str) -> Path:
    script = tmp_path / "multi"
    script.write_text("#!/bin/sh\n" + body)
    script.chmod(0o755)
    return script


def test_repo_names_skip_the_binary_when_there_is_no_multi_json(tmp_path, monkeypatch):
    def explode(name):
        raise AssertionError("binary should not be resolved")

    monkeypatch.setattr(multi_api, "resolve_tool_binary", explode)
    assert multi_api.list_project_repo_names(tmp_path) == []
    assert multi_api.get_project_subrepos(tmp_path) == []


def test_repo_names_and_subrepos_come_from_multi_api(tmp_path, monkeypatch):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "multi.json").write_text(json.dumps({"repos": []}))
    calls = tmp_path / "calls.log"
    fake = _fake_multi(
        tmp_path,
        f'echo "$@" >> "{calls}"\n'
        'case "$2" in\n'
        '  repo-names) echo \'["api", "web"]\' ;;\n'
        f'  subrepos) echo \'[{{"name": "api", "path": "{workspace}/api"}}]\' ;;\n'
        "esac\n",
    )
    monkeypatch.setattr(multi_api, "resolve_tool_binary", lambda name: str(fake))

    assert multi_api.list_project_repo_names(workspace) == ["api", "web"]
    assert multi_api.get_project_subrepos(workspace) == [
        {"name": "api", "path": f"{workspace}/api"}
    ]
    assert calls.read_text().splitlines() == [
        f"api repo-names {workspace}",
        f"api subrepos {workspace}",
    ]


def test_status_and_diff_are_json_strings(tmp_path, monkeypatch):
    fake = _fake_multi(
        tmp_path,
        'case "$2" in\n'
        "  project-status) echo '\"dirty\"' ;;\n"
        "  repo-diff) printf '%s' '\"--- a/x\\n+++ b/x\"' ;;\n"
        "esac\n",
    )
    monkeypatch.setattr(multi_api, "resolve_tool_binary", lambda name: str(fake))
    assert multi_api.get_project_status(tmp_path) == "dirty"
    assert multi_api.get_repo_diff(tmp_path) == "--- a/x\n+++ b/x"


def test_missing_binary_and_failures_raise(tmp_path, monkeypatch):
    monkeypatch.setattr(multi_api, "resolve_tool_binary", lambda name: None)
    with pytest.raises(multi_api.MultiUnavailableError, match="not found"):
        multi_api.get_project_status(tmp_path)

    fake = _fake_multi(tmp_path, "echo 'boom' >&2\nexit 2\n")
    monkeypatch.setattr(multi_api, "resolve_tool_binary", lambda name: str(fake))
    with pytest.raises(multi_api.MultiUnavailableError, match="boom"):
        multi_api.get_project_status(tmp_path)


def test_real_multi_binary_answers_repo_names(tmp_path):
    """The multi-workspace dependency installs a `multi` binary with `api`."""
    multi_bin = tool_binaries.resolve_tool_binary("multi")
    assert multi_bin, "multi binary not installed in this environment"
    workspace = tmp_path / "ws"
    (workspace / "api").mkdir(parents=True)
    (workspace / "multi.json").write_text(
        json.dumps(
            {"repos": [{"url": "https://github.com/example/api", "name": "api"}]}
        )
    )
    subprocess.run(["git", "init", "-q", str(workspace)], check=True)
    assert multi_api.list_project_repo_names(workspace) == ["api"]
    assert multi_api.list_project_repo_names(workspace / "api") == []
    assert multi_api.get_project_status(workspace / "api") == "no_git"


def test_tool_binary_candidates_prefer_the_running_environment(monkeypatch):
    candidates = tool_binaries.preferred_tool_binary_candidates("multi")
    assert candidates[0].name == "multi"
    assert candidates[0].parent == Path(os.sys.executable).resolve().parent
    assert len(candidates) == len(set(candidates))
