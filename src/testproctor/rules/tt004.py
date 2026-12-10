"""TT004: expected value changed while production code also changed."""

from __future__ import annotations

from testproctor.model import Finding, RuleContext, TestFile
from testproctor.parsers.python import index_tests
from testproctor.rules.base import Rule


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
        before_map = index_tests(before.tests)
        after_map = index_tests(after.tests)

        for qualname, old in before_map.items():
            new = after_map.get(qualname)
            if new is None:
                continue
            old_expected = [a.expected for a in old.assertions if a.expected is not None]
            new_expected = [a.expected for a in new.assertions if a.expected is not None]
            # Same number of comparable asserts but different expected literals
            if not old_expected or len(old_expected) != len(new_expected):
                # Also flag if any old expected disappeared and a different one appeared
                old_set, new_set = set(old_expected), set(new_expected)
                if not old_set or old_set == new_set:
                    continue
                changed = sorted(old_set - new_set)
                added = sorted(new_set - old_set)
            else:
                pairs = list(zip(old_expected, new_expected))
                changed_pairs = [(o, n) for o, n in pairs if o != n]
                if not changed_pairs:
                    continue
                changed = [o for o, _ in changed_pairs]
                added = [n for _, n in changed_pairs]

            detail_parts = []
            for o, n in zip(changed, added):
                detail_parts.append(f"- assert … == {o}   + assert … == {n}")
            if not detail_parts:
                detail_parts.append(f"- {', '.join(changed)} → {', '.join(added)}")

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
                    detail="\n         ".join(detail_parts),
                )
            )
        return findings
