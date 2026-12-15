"""Project inspection through the `multi` binary (`multi api ...`).

`multi-workspace` 4.x on PyPI ships a Rust binary and no importable Python
package, so repo names, sub-repos, git status and diffs come from `multi api`,
which prints one JSON value per call. Semantics match the former
`multi.app_api` functions of the same names.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, TypedDict

from openbase_coder_cli.services.tool_binaries import resolve_tool_binary

MULTI_API_TIMEOUT_SECONDS = 60


class SubRepoPayload(TypedDict):
    name: str
    path: str


class MultiUnavailableError(RuntimeError):
    """The `multi` binary is missing or `multi api` failed."""


def multi_api(*args: str) -> Any:
    """Run `multi api ARGS...` and return its parsed JSON output."""
    multi_bin = resolve_tool_binary("multi")
    if not multi_bin:
        raise MultiUnavailableError(
            "The `multi` binary was not found. Install the multi-workspace package "
            "into this environment (it is a declared dependency) or put `multi` on PATH."
        )
    result = subprocess.run(
        [multi_bin, "api", *args],
        capture_output=True,
        text=True,
        timeout=MULTI_API_TIMEOUT_SECONDS,
        check=False,
    )
    if result.returncode != 0:
        detail = (
            result.stderr.strip()
            or result.stdout.strip()
            or f"exit {result.returncode}"
        )
        raise MultiUnavailableError(f"`multi api {' '.join(args)}` failed: {detail}")
    return json.loads(result.stdout)


def list_project_repo_names(repo_path: str | Path) -> list[str]:
    """Names of repos declared in repo_path's own multi.json ([] when absent/invalid).

    Only a multi.json directly inside repo_path counts, never one in a parent
    directory, so callers can probe arbitrary directories. Directories without
    a multi.json are answered without spawning the binary.
    """
    directory = Path(repo_path)
    if not (directory / "multi.json").is_file():
        return []
    return [str(name) for name in multi_api("repo-names", str(directory))]


def get_project_subrepos(repo_path: str | Path) -> list[SubRepoPayload]:
    """Name and absolute path of each repo declared by repo_path's multi.json."""
    directory = Path(repo_path)
    if not (directory / "multi.json").is_file():
        return []
    return [
        {"name": str(entry["name"]), "path": str(entry["path"])}
        for entry in multi_api("subrepos", str(directory))
    ]


def get_project_status(repo_path: str | Path) -> str:
    """Worst git status across repo_path and its sub-repos.

    One of "clean", "dirty", "out-of-sync", "no_git", "missing" or "unknown".
    """
    return str(multi_api("project-status", str(repo_path)))


def get_repo_diff(repo_path: str | Path) -> str:
    """Tracked plus untracked diff of one repository ("" when not a git repo root)."""
    return str(multi_api("repo-diff", str(repo_path)))
