"""Configuration loading and its effect on findings / exit codes."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from testproctor.cli import main
from testproctor.config import DEFAULT_SEVERITY, Config, ConfigError, load_config
from testproctor.model import Finding


def _finding(rule: str, severity: str = "error") -> Finding:
    return Finding(rule, severity, "tests/test_x.py", 1, "msg")  # type: ignore[arg-type]


def test_defaults_do_not_block_on_noisy_rules():
    assert DEFAULT_SEVERITY["TT002"] == "warning"
    assert DEFAULT_SEVERITY["TT004"] == "warning"
    assert DEFAULT_SEVERITY["TT001"] == "error"
    applied = Config().apply([_finding("TT002", "error")])
    assert applied[0].severity == "warning"


def test_load_from_pyproject(tmp_path: Path):
    (tmp_path / "pyproject.toml").write_text(
        '[tool.testproctor]\nfail_on = "warning"\ndisable = ["tt004"]\n'
        '[tool.testproctor.severity]\nTT002 = "error"\n'
    )
    cfg = load_config(tmp_path)
    assert cfg.fail_on == "warning"
    assert cfg.severity["TT004"] == "off"
    assert cfg.severity["TT002"] == "error"
    assert cfg.apply([_finding("TT004", "warning")]) == []


def test_dedicated_file_wins(tmp_path: Path):
    (tmp_path / "pyproject.toml").write_text('[tool.testproctor]\nfail_on = "never"\n')
    (tmp_path / ".testproctor.toml").write_text('fail_on = "warning"\n')
    assert load_config(tmp_path).fail_on == "warning"


@pytest.mark.parametrize(
    "body",
    [
        '[tool.testproctor]\ndisable = ["TT999"]\n',
        '[tool.testproctor]\nfail_on = "sometimes"\n',
        '[tool.testproctor.severity]\nTT001 = "loud"\n',
        '[tool.testproctor]\ntypo = 1\n',
    ],
)
def test_invalid_config_is_rejected(tmp_path: Path, body: str):
    (tmp_path / "pyproject.toml").write_text(body)
    with pytest.raises(ConfigError):
        load_config(tmp_path)


def _repo(tmp_path: Path) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text(
        "def test_a():\n    assert f(1) == 1\n    assert f(2) == 2\n"
    )
    git("add", ".")
    git("commit", "-qm", "init")
    return tmp_path


def test_cli_disable_and_fail_on(tmp_path: Path, capsys):
    repo = _repo(tmp_path)
    (repo / "tests" / "test_a.py").write_text("def test_a():\n    assert f(1) == 1\n")
    assert main(["check", "--cwd", str(repo)]) == 1
    assert main(["check", "--cwd", str(repo), "--disable", "TT001"]) == 0
    assert main(["check", "--cwd", str(repo), "--fail-on", "never"]) == 0
    capsys.readouterr()


def test_cli_reports_config_errors(tmp_path: Path, capsys):
    repo = _repo(tmp_path)
    (repo / "pyproject.toml").write_text('[tool.testproctor]\ndisable = ["nope"]\n')
    assert main(["check", "--cwd", str(repo)]) == 2
    assert "unknown rule" in capsys.readouterr().err
