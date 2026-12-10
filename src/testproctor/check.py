"""Orchestrate collect → parse → rules → suppress."""

from __future__ import annotations

from pathlib import Path

from testproctor.collect import CollectError, collect_diff_pairs
from testproctor.model import CheckResult, DiffPair
from testproctor.report.text import sort_findings
from testproctor.rules import run_rules
from testproctor.suppress import apply_suppressions


def check_pairs(pairs: list[DiffPair]) -> CheckResult:
    """Run rules on pre-collected DiffPairs (useful for tests)."""
    findings = []
    for pair in pairs:
        file_findings = run_rules(pair)
        source = pair.after if pair.after is not None else pair.before or ""
        file_findings = apply_suppressions(source, pair.path, file_findings)
        findings.extend(file_findings)
    return CheckResult(findings=sort_findings(findings))


def run_check(
    *,
    cwd: Path | None = None,
    base: str | None = None,
    staged: bool = False,
) -> CheckResult:
    """Collect git diffs and run the rule engine."""
    pairs = collect_diff_pairs(cwd=cwd, base=base, staged=staged)
    return check_pairs(pairs)


__all__ = ["CollectError", "check_pairs", "run_check"]
