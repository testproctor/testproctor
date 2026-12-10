"""TT005: exception caught and silenced inside a test."""

from __future__ import annotations

from testproctor.model import Finding, RuleContext, TestFile
from testproctor.parsers.python import index_tests
from testproctor.rules.base import Rule


class TT005(Rule):
    id = "TT005"
    severity = "error"

    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        findings: list[Finding] = []
        before_map = index_tests(before.tests)
        for test in after.tests:
            old = before_map.get(test.qualname)
            old_count = (
                sum(1 for h in old.exception_handlers if h.silenced) if old else 0
            )
            new_silenced = [h for h in test.exception_handlers if h.silenced]
            if old is None:
                to_flag = new_silenced
            elif len(new_silenced) > old_count:
                to_flag = new_silenced[old_count:]
            else:
                to_flag = []
            for handler in to_flag:
                findings.append(
                    Finding(
                        rule=self.id,
                        severity="error",
                        file=after.path,
                        line=handler.line,
                        message="Exception caught and silenced inside a test",
                        detail=test.qualname,
                    )
                )
        return findings
