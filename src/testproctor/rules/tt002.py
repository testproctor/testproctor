"""TT002: test deleted or renamed without a substitute."""

from __future__ import annotations

from testproctor.model import Finding, RuleContext, TestCase, TestFile
from testproctor.parsers.python import index_tests
from testproctor.rules.base import Rule


class TT002(Rule):
    id = "TT002"
    severity = "error"

    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        if not before.tests:
            return []

        before_map = index_tests(before.tests)
        after_map = index_tests(after.tests)
        new_tests = [t for q, t in after_map.items() if q not in before_map]
        file_deleted = bool(before.source.strip()) and not after.source.strip()

        findings: list[Finding] = []
        for qualname, old in before_map.items():
            if qualname in after_map:
                continue
            if _has_substitute(old, new_tests):
                continue
            message = (
                "Test deleted without a substitute"
                if file_deleted or not new_tests
                else "Test removed or renamed without a clear substitute"
            )
            findings.append(
                Finding(
                    rule=self.id,
                    severity="error",
                    file=after.path or before.path,
                    line=old.line,
                    message=message,
                    detail=qualname,
                )
            )
        return findings


def _has_substitute(old: TestCase, new_tests: list[TestCase]) -> bool:
    """True if some new test looks like a rename of ``old`` (same assertions)."""
    old_asserts = {a.text.strip() for a in old.assertions}
    if not old_asserts:
        return False
    for new in new_tests:
        new_asserts = {a.text.strip() for a in new.assertions}
        if old_asserts == new_asserts:
            return True
    return False
