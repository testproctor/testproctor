"""Report formatters."""

from __future__ import annotations

from testproctor.model import CheckResult
from testproctor.report.json_report import format_json
from testproctor.report.sarif import format_sarif
from testproctor.report.text import exit_code, format_text, sort_findings


def format_report(result: CheckResult, fmt: str = "text") -> str:
    if fmt == "json":
        return format_json(result)
    if fmt == "sarif":
        return format_sarif(result)
    if fmt == "text":
        return format_text(result)
    raise ValueError(f"unknown format: {fmt}")


__all__ = [
    "exit_code",
    "format_json",
    "format_report",
    "format_sarif",
    "format_text",
    "sort_findings",
]
