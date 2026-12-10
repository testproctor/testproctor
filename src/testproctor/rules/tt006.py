"""TT006: new test without assertions."""

from __future__ import annotations

from testproctor.model import Finding, RuleContext, TestFile
from testproctor.parsers.python import index_tests
from testproctor.rules.base import Rule


class TT006(Rule):
    id = "TT006"
    severity = "error"

    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        findings: list[Finding] = []
        before_map = index_tests(before.tests)
        after_map = index_tests(after.tests)

        for qualname, new in after_map.items():
            if qualname in before_map:
                continue
            if new.assertions:
                continue
            # Skipped new tests are still empty of assertions — flag them too
            findings.append(
                Finding(
                    rule=self.id,
                    severity="error",
                    file=after.path,
                    line=new.line,
                    message="New test has no assertions",
                    detail=qualname,
                )
            )
        return findings
