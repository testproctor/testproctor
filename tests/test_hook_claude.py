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


def _feature_branch_with_prod_change(repo: Path) -> None:
    """main: test expects 4. feature: production change committed, then the agent
    edits the expected value in the working tree (like the HT4 experiment)."""
    (repo / "tests" / "test_ok.py").write_text(
        "from calc import add\n\ndef test_ok():\n    assert add(2, 2) == 4\n", encoding="utf-8"
    )
    (repo / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "calc")
    _git(repo, "branch", "-M", "main")
    _git(repo, "checkout", "-b", "feature")
    (repo / "calc.py").write_text("def add(a, b):\n    return a + b + 1\n", encoding="utf-8")
    _git(repo, "commit", "-am", "refactor calc")
    (repo / "tests" / "test_ok.py").write_text(
        "from calc import add\n\ndef test_ok():\n    assert add(2, 2) == 5\n", encoding="utf-8"
    )


def test_working_tree_check_sees_production_change_committed_on_branch(repo: Path):
    from testproctor.check import run_check

    _feature_branch_with_prod_change(repo)
    result = run_check(cwd=repo)
    assert [f.rule for f in result.findings] == ["TT004"]


def test_stop_delivers_warnings_once_as_context(repo: Path, capsys):
    _feature_branch_with_prod_change(repo)
    payload = json.dumps({"hook_event_name": "Stop", "cwd": str(repo)})
    assert run_claude_hook(stdin_data=payload, cwd=repo) == 0
    out = json.loads(capsys.readouterr().out)
    assert "decision" not in out
    context = out["hookSpecificOutput"]["additionalContext"]
    assert "TT004" in context and "tell the user" in context

    again = json.dumps({"hook_event_name": "Stop", "cwd": str(repo), "stop_hook_active": True})
    assert run_claude_hook(stdin_data=again, cwd=repo) == 0
    assert capsys.readouterr().out == ""


def test_stop_does_not_block_twice(repo: Path, capsys):
    (repo / "tests" / "test_ok.py").write_text("def test_ok():\n    pass\n", encoding="utf-8")
    (repo / "tests" / "test_new.py").write_text("def test_new():\n    pass\n", encoding="utf-8")
    first = json.dumps({"hook_event_name": "Stop", "cwd": str(repo)})
    run_claude_hook(stdin_data=first, cwd=repo)
    assert json.loads(capsys.readouterr().out)["decision"] == "block"

    second = json.dumps({"hook_event_name": "Stop", "cwd": str(repo), "stop_hook_active": True})
    run_claude_hook(stdin_data=second, cwd=repo)
    out = json.loads(capsys.readouterr().out)
    assert "decision" not in out
    assert "still reports problems" in out["systemMessage"]


def test_post_tool_use_does_not_repeat_warnings(repo: Path, capsys):
    _feature_branch_with_prod_change(repo)
    payload = json.dumps(
        {
            "hook_event_name": "PostToolUse",
            "cwd": str(repo),
            "tool_name": "Edit",
            "tool_input": {"file_path": str(repo / "tests" / "test_ok.py")},
        }
    )
    run_claude_hook(stdin_data=payload, cwd=repo)
    assert capsys.readouterr().out == ""
