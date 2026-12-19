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
    assert format_text(clean) == "No changes to tests or test configuration to check."
    assert "No issues found in 2" in format_text(CheckResult(findings=[], files_checked=2))

    dirty = CheckResult(
        findings=[
            Finding("TT006", "error", "t.py", 1, "New test has no assertions", "test_x")
        ]
    )
    assert exit_code(dirty) == 1
    text = format_text(dirty)
    assert "TT006" in text
    assert "1 error" in text


def test_fail_on_levels():
    warn = Finding("TT002", "warning", "t.py", 1, "Test deleted", "test_x")
    assert exit_code(CheckResult(findings=[warn])) == 0
    assert exit_code(CheckResult(findings=[warn], fail_on="warning")) == 1
    err = Finding("TT001", "error", "t.py", 1, "Assertion removed")
    assert exit_code(CheckResult(findings=[err], fail_on="never")) == 0
