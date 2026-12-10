"""CLI smoke tests."""

from testproctor.cli import main
from testproctor.model import CheckResult, Finding
from testproctor.report.text import exit_code, format_text


def test_version(capsys):
    assert main(["--version"]) == 0
    assert "testproctor" in capsys.readouterr().out


def test_help_without_command(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "check" in out


def test_format_and_exit_codes():
    clean = CheckResult(findings=[])
    assert exit_code(clean) == 0
    assert format_text(clean) == "No issues found."

    dirty = CheckResult(
        findings=[
            Finding("TT006", "error", "t.py", 1, "New test has no assertions", "test_x")
        ]
    )
    assert exit_code(dirty) == 1
    text = format_text(dirty)
    assert "TT006" in text
    assert "1 error" in text
