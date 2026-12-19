"""Plain-text report and process exit codes."""

from __future__ import annotations

from testproctor.model import CheckResult, Finding
from testproctor.rules.help import ACTIONS


def format_text(result: CheckResult) -> str:
    findings = result.findings
    if not findings:
        if not result.files_checked:
            return "No changes to tests or test configuration to check."
        return f"No issues found in {result.files_checked} changed test/config file(s)."

    lines: list[str] = []
    current_file = None
    for f in findings:
        if current_file is not None and f.file != current_file:
            lines.append("")
        current_file = f.file
        mark = "✗" if f.severity == "error" else "⚠"
        lines.append(f"{mark} {f.rule}  {f.file}:{f.line}  {f.message}")
        if f.detail:
            for detail_line in f.detail.splitlines():
                lines.append(f"         {detail_line.strip()}")

    rules = sorted({f.rule for f in findings})
    lines.append("")
    lines.append("How to resolve:")
    for rule in rules:
        if rule in ACTIONS:
            lines.append(f"  {rule}  {ACTIONS[rule]}")
    lines.append(
        "  Intentional? Add `# testproctor: allow TTxxx -- reason` (`// ...` in JS/TS) on the "
        "reported line or the line above it."
    )
    lines.append("")
    outcome = f"failing (fail-on={result.fail_on})" if result.failed else "not failing"
    files = len({f.file for f in findings})
    lines.append(
        f"{result.errors} error(s) · {result.warnings} warning(s) in {files} file(s) · {outcome}. "
        "Findings are heuristic signals for review, not proof of cheating."
    )
    return "\n".join(lines)


def exit_code(result: CheckResult, *, usage_error: bool = False) -> int:
    """0 not failing · 1 findings at or above ``fail_on`` · 2 usage/config error."""
    if usage_error:
        return 2
    return 1 if result.failed else 0


def sort_findings(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: (f.file, f.line, f.rule))
