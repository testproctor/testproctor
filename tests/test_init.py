"""Tests for testproctor init / pre-commit installation."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from testproctor.cli import main
from testproctor.integrations.precommit import HOOK_MARKER, InitError, init_precommit


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init")
    return tmp_path


def test_init_writes_executable_hook(repo: Path):
    hook = init_precommit(repo)
    assert hook.exists()
    text = hook.read_text(encoding="utf-8")
    assert HOOK_MARKER in text
    assert "testproctor check --staged" in text
    assert hook.stat().st_mode & 0o111


def test_init_refuses_foreign_hook(repo: Path):
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text("#!/bin/sh\necho other\n", encoding="utf-8")
    with pytest.raises(InitError, match="already exists"):
        init_precommit(repo)
    init_precommit(repo, force=True)
    assert HOOK_MARKER in hook.read_text(encoding="utf-8")


def test_cli_init(repo: Path, capsys):
    assert main(["init", "--cwd", str(repo)]) == 0
    out = capsys.readouterr().out
    assert "Installed pre-commit hook" in out
    assert "Claude Code hooks" in out
    assert "Cursor rule" in out


def test_cli_init_pre_commit_only(repo: Path, capsys):
    assert main(["init", "--pre-commit", "--cwd", str(repo)]) == 0
    out = capsys.readouterr().out
    assert "Installed pre-commit hook" in out
    assert "Claude Code" not in out
