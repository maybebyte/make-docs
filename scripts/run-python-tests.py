#!/usr/bin/env python3
"""Run direct-execution Python tests for repository helper scripts."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def discover_test_commands(root: Path) -> list[list[str]]:
    commands: list[list[str]] = []

    skill_tests = sorted(root.glob("packages/skills/**/scripts/test_*.py"))
    commands.extend([sys.executable, "-B", str(path.relative_to(root))] for path in skill_tests)

    docs_tests_dir = root / "packages/docs/tests"
    if docs_tests_dir.is_dir():
        docs_tests = sorted(docs_tests_dir.glob("test_*.py"))
        commands.extend([sys.executable, "-B", str(path.relative_to(root))] for path in docs_tests)

    commands.append(
        [
            sys.executable,
            "-B",
            "packages/docs/template/.make-docs/scripts/check_path_hygiene.py",
            "--self-test",
        ]
    )

    return commands


def run_command(command: list[str], root: Path, env: dict[str, str]) -> int:
    print(f"$ {' '.join(command)}", flush=True)
    completed = subprocess.run(command, cwd=root, env=env, check=False)
    if completed.returncode != 0:
        print(f"Command failed with exit code {completed.returncode}: {' '.join(command)}", file=sys.stderr)
    return completed.returncode


def main() -> int:
    root = repo_root()
    env = os.environ.copy()
    env.setdefault("HYPOTHESIS_STORAGE_DIRECTORY", str(root / ".hypothesis"))

    failed = False
    for command in discover_test_commands(root):
        if run_command(command, root, env) != 0:
            failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
