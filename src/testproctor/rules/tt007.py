"""TT007: trivial assertion as the only assertion in a test."""

from __future__ import annotations

from testproctor.model import Finding, RuleContext, TestFile
from testproctor.rules.base import Rule


class TT007(Rule):
    id = "TT007"
    severity = "warning"

    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        findings: list[Finding] = []
        for test in after.tests:
            asserts = [
                a for a in test.assertions if a.kind in {"assert", "expect"}
            ]
            others = [
                a for a in test.assertions if a.kind not in {"assert", "expect"}
            ]
            if others:
                continue
            if not asserts:
                continue
            if all(a.trivial for a in asserts):
                findings.append(
                    Finding(
                        rule=self.id,
                        severity="warning",
                        file=after.path,
                        line=asserts[0].line,
                        message="Test only has trivial assertion(s)",
                        detail=f"{test.qualname}: {asserts[0].text}",
                    )
                )
        return findings
