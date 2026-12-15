"""TT004: expected value changed while production code also changed."""

from __future__ import annotations

from collections import Counter, defaultdict

from testproctor.model import Finding, RuleContext, TestCase, TestFile
from testproctor.rules.base import Rule, format_row, paired_tests, table_changes


class TT004(Rule):
    id = "TT004"
    severity = "warning"

    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        if ctx is None or not ctx.production_code_changed:
            return []
        if not before.tests or not after.tests:
            return []

        findings: list[Finding] = []
        for old, new in paired_tests(before, after):
            changes = _changed_expectations(old, new)
            row_changes, _ = table_changes(old, new)
            changes += [("data-table row", format_row(o), format_row(n)) for o, n in row_changes]
            if not changes:
                continue
            findings.append(
                Finding(
                    rule=self.id,
                    severity="warning",
                    file=after.path,
                    line=new.line,
                    message=(
                        "Expected value changed in an existing test while "
                        "production code also changed"
                    ),
                    detail="\n         ".join(
                        f"{head}: {_one_line(o)} → {_one_line(n)}" for head, o, n in changes
                    ),
                )
            )
        return findings


def _expectations(test: TestCase) -> dict[str, Counter[str]]:
    out: dict[str, Counter[str]] = defaultdict(Counter)
    for a in test.assertions:
        if a.expected is not None and a.head:
            out[a.head][a.expected] += 1
    return out


def _changed_expectations(old: TestCase, new: TestCase) -> list[tuple[str, str, str]]:
    """(head, old value, new value) for checks that kept their subject but not their value.

    Reordering assertions, adding new ones or removing them is not a value change
    (removals are TT001's job).
    """
    before, after = _expectations(old), _expectations(new)
    changes: list[tuple[str, str, str]] = []
    for head in sorted(before.keys() & after.keys()):
        gone = sorted((before[head] - after[head]).elements())
        came = sorted((after[head] - before[head]).elements())
        for o, n in zip(gone, came):
            changes.append((head, o, n))
    return changes


def _one_line(value: str, limit: int = 120) -> str:
    text = " ".join(value.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"
