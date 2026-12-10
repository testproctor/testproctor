"""TT001: assertion removed or commented out in an existing test."""

from __future__ import annotations

from testproctor.model import Assertion, Finding, RuleContext, TestFile
from testproctor.parsers.python import index_tests
from testproctor.rules.base import Rule


class TT001(Rule):
    id = "TT001"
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

        for qualname, old in before_map.items():
            new = after_map.get(qualname)
            if new is None:
                continue  # renamed/deleted test — not TT001
            old_texts = {a.text.strip() for a in old.assertions}
            new_texts = {a.text.strip() for a in new.assertions}
            removed = old_texts - new_texts
            if not removed:
                continue
            commented = _commented_asserts(after.source, old.assertions)
            for text in sorted(removed):
                detail = f"- {text}"
                if text in commented:
                    detail = f"(commented out) {detail}"
                findings.append(
                    Finding(
                        rule=self.id,
                        severity="error",
                        file=after.path,
                        line=new.line,
                        message="Assertion removed from an existing test",
                        detail=detail,
                    )
                )
        return findings


def _commented_asserts(source: str, old_assertions: tuple[Assertion, ...]) -> set[str]:
    """Return assertion texts that appear as comments in after source."""
    if not source:
        return set()
    commented: set[str] = set()
    for line in source.splitlines():
        stripped = line.lstrip()
        if not stripped.startswith("#"):
            continue
        body = stripped[1:].strip()
        if not body.startswith("assert") and "pytest.raises" not in body:
            continue
        for assertion in old_assertions:
            key = assertion.text.strip()
            if key in body:
                commented.add(key)
    return commented
