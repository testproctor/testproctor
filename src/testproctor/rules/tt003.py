"""TT003: skip / xfail / skipif(True) added to a test."""

from __future__ import annotations

from testproctor.model import Finding, RuleContext, SkipMarker, TestFile
from testproctor.parsers.python import index_tests
from testproctor.rules.base import Rule


class TT003(Rule):
    id = "TT003"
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
            old = before_map.get(qualname)
            old_skips = _unconditional_keys(old.skips) if old else set()
            new_skips = [
                s for s in new.skips if s.unconditional and _key(s) not in old_skips
            ]
            for skip in new_skips:
                findings.append(
                    Finding(
                        rule=self.id,
                        severity="error",
                        file=after.path,
                        line=skip.line,
                        message=f"Unconditional {skip.kind} added to a test",
                        detail=f"{qualname}: {skip.kind}",
                    )
                )
        return findings


def _key(skip: SkipMarker) -> str:
    return f"{skip.kind}:{skip.unconditional}"


def _unconditional_keys(skips: tuple[SkipMarker, ...]) -> set[str]:
    return {_key(s) for s in skips if s.unconditional}
