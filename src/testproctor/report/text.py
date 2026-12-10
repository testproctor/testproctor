"""Plain-text report and process exit codes."""

from __future__ import annotations

from testproctor.model import CheckResult, Finding


def format_text(result: CheckResult) -> str:
    findings = result.findings
    if not findings:
        return "No issues found."

    lines: list[str] = []
    for f in findings:
        mark = "✗" if f.severity == "error" else "⚠"
        lines.append(f"{mark} {f.rule}  {f.file}:{f.line}  {f.message}")
        if f.detail:
            lines.append(f"         {f.detail}")
    lines.append("")
    blocked = "commit blocked" if result.errors else "ok"
    lines.append(
        f"{result.errors} error(s) · {result.warnings} warning(s) · {blocked}."
    )
    return "\n".join(lines)


def exit_code(result: CheckResult, *, usage_error: bool = False) -> int:
    """0 clean · 1 findings with errors · 2 usage/config error."""
    if usage_error:
        return 2
    if result.errors:
        return 1
    return 0


def sort_findings(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: (f.file, f.line, f.rule))
