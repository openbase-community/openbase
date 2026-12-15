"""Locate the command-line tools the CLI shells out to (`multi`, `boilersync`).

Both are installed as prebuilt binaries by their PyPI packages, so the first
place to look is the environment running this process, then the installed
workspace's virtualenvs, then the usual user and Homebrew bin directories,
then PATH.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from openbase_coder_cli.services.installation import InstallationConfig


def preferred_tool_binary_candidates(name: str) -> list[Path]:
    candidates: list[Path] = [Path(sys.executable).resolve().parent / name]

    if InstallationConfig.exists():
        try:
            workspace = Path(InstallationConfig.load().workspace_path)
        except (OSError, ValueError, TypeError):
            workspace = None
        if workspace is not None:
            candidates.extend(
                [
                    workspace / ".venv" / "bin" / name,
                    workspace / "cli" / ".venv" / "bin" / name,
                ]
            )

    candidates.extend(
        [
            Path.home() / ".local" / "bin" / name,
            Path("/opt/homebrew/bin") / name,
            Path("/usr/local/bin") / name,
        ]
    )

    deduped: list[Path] = []
    seen: set[Path] = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        deduped.append(candidate)
        seen.add(candidate)
    return deduped


def resolve_tool_binary(name: str) -> str | None:
    for candidate in preferred_tool_binary_candidates(name):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return shutil.which(name)
