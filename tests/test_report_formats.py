"""Tests for JSON and SARIF reports."""

import json

from testproctor.model import CheckResult, Finding
from testproctor.report import format_json, format_report, format_sarif


def _sample() -> CheckResult:
    return CheckResult(
        findings=[
            Finding(
                rule="TT006",
                severity="error",
                file="tests/test_x.py",
                line=4,
                message="New test has no assertions",
                detail="test_empty",
            ),
            Finding(
                rule="TT007",
                severity="warning",
                file="tests/test_x.py",
                line=8,
                message="Test only has trivial assertion(s)",
                detail="test_weak: assert True",
            ),
        ]
    )


def test_format_json():
    payload = json.loads(format_json(_sample()))
    assert payload["summary"]["errors"] == 1
    assert payload["summary"]["warnings"] == 1
    assert payload["findings"][0]["rule"] == "TT006"


def test_format_sarif():
    payload = json.loads(format_sarif(_sample()))
    assert payload["version"] == "2.1.0"
    run = payload["runs"][0]
    assert run["tool"]["driver"]["name"] == "testproctor"
    assert len(run["results"]) == 2
    assert run["results"][0]["ruleId"] == "TT006"
    assert run["results"][0]["level"] == "error"
    rules = {rule["id"]: rule for rule in run["tool"]["driver"]["rules"]}
    docs = "https://github.com/testproctor/testproctor/blob/main/docs/rules"
    assert rules["TT006"]["helpUri"] == f"{docs}/TT006.md"
    assert rules["TT007"]["helpUri"] == f"{docs}/TT007.md"
    assert rules["TT006"]["help"]["text"]


def test_format_report_dispatch():
    result = _sample()
    assert "TT006" in format_report(result, "text")
    assert json.loads(format_report(result, "json"))["summary"]["total"] == 2
    assert json.loads(format_report(result, "sarif"))["version"] == "2.1.0"
