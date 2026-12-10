"""Orchestrate collect → parse → rules → suppress."""

from __future__ import annotations

from pathlib import Path

from testproctor.collect import CollectError, collect
from testproctor.model import CheckResult, DiffPair, RuleContext
from testproctor.report.text import sort_findings
from testproctor.rules import run_rules
from testproctor.suppress import apply_suppressions


def check_pairs(
    pairs: list[DiffPair],
    *,
    ctx: RuleContext | None = None,
) -> CheckResult:
    """Run rules on pre-collected DiffPairs (useful for tests)."""
    context = ctx or RuleContext(
        production_code_changed=False,
        changed_paths=tuple(p.path for p in pairs),
    )
    findings = []
    for pair in pairs:
        file_findings = run_rules(pair, ctx=context)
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
    result = collect(cwd=cwd, base=base, staged=staged)
    ctx = RuleContext(
        production_code_changed=result.production_code_changed,
        changed_paths=result.all_changed_paths,
    )
    return check_pairs(result.pairs, ctx=ctx)


__all__ = ["CollectError", "check_pairs", "run_check"]
