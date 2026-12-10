"""Tests for Claude Code hook handler and installer."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from testproctor.cli import main
from testproctor.integrations.claude import init_claude, run_claude_hook
from testproctor.integrations.precommit import InitError


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "t@t.com")
    _git(tmp_path, "config", "user.name", "T")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_ok.py").write_text(
        "def test_ok():\n    assert 1 + 1 == 2\n",
        encoding="utf-8",
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")
    return tmp_path


def test_hook_clean_edit(repo: Path, capsys):
    payload = {
        "hook_event_name": "PostToolUse",
        "tool_input": {"file_path": str(repo / "tests" / "test_ok.py")},
        "cwd": str(repo),
    }
    code = run_claude_hook(stdin_data=json.dumps(payload), cwd=repo)
    assert code == 0
    assert capsys.readouterr().out == ""


def test_hook_blocks_on_cheat(repo: Path, capsys):
    target = repo / "tests" / "test_ok.py"
    target.write_text(
        "def test_ok():\n    assert 1 + 1 == 2\n\ndef test_empty():\n    pass\n",
        encoding="utf-8",
    )
    payload = {
        "hook_event_name": "PostToolUse",
        "tool_input": {"file_path": str(target)},
        "cwd": str(repo),
    }
    code = run_claude_hook(stdin_data=json.dumps(payload), cwd=repo)
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["decision"] == "block"
    assert "TT006" in out["reason"]


def test_hook_skips_readme(repo: Path, capsys):
    (repo / "README.md").write_text("hello", encoding="utf-8")
    payload = {
        "hook_event_name": "PostToolUse",
        "tool_input": {"file_path": str(repo / "README.md")},
        "cwd": str(repo),
    }
    # Also plant a cheat — hook should skip because file isn't checkable
    (repo / "tests" / "test_ok.py").write_text("def test_empty():\n    pass\n", encoding="utf-8")
    code = run_claude_hook(stdin_data=json.dumps(payload), cwd=repo)
    assert code == 0
    assert capsys.readouterr().out == ""


def test_init_claude_writes_settings(repo: Path):
    path = init_claude(repo)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert "PostToolUse" in data["hooks"]
    assert "Stop" in data["hooks"]
    assert data["_testproctor"] == "testproctor-managed"


def test_init_claude_refuses_conflict(repo: Path):
    settings = repo / ".claude" / "settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(
        json.dumps({"hooks": {"PostToolUse": [{"matcher": "*", "hooks": []}]}}),
        encoding="utf-8",
    )
    with pytest.raises(InitError, match="already has hooks"):
        init_claude(repo)
    init_claude(repo, force=True)


def test_cli_init_claude(repo: Path, capsys):
    assert main(["init", "--claude", "--cwd", str(repo)]) == 0
    assert "Claude Code hooks" in capsys.readouterr().out
