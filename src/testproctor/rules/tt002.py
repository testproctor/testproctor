"""TT002: test deleted or renamed without a substitute."""

from __future__ import annotations

from pathlib import Path

from testproctor.collect import is_production_path, unit_name
from testproctor.model import Finding, RuleContext, TestCase, TestFile
from testproctor.parsers.python import index_tests
from testproctor.rules.base import Rule, assertion_keys, renamed_tests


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
        context = ctx or RuleContext()

        before_map = index_tests(before.tests)
        after_map = index_tests(after.tests)
        new_tests = [t for q, t in after_map.items() if q not in before_map]
        file_deleted = bool(before.source.strip()) and not after.source.strip()

        if file_deleted and _unit_deleted_too(before.path, context.deleted_paths):
            return []  # feature removed: the module and its tests went away together

        renamed = renamed_tests(before, after)
        renamed_to = {id(new) for _, new in renamed.values()}
        candidates = [
            *(t for t in new_tests if id(t) not in renamed_to),
            *(t for t in context.added_tests if t not in new_tests),
        ]
        findings: list[Finding] = []
        old_order = list(before_map)
        for index, (qualname, old) in enumerate(before_map.items()):
            if qualname in after_map or qualname in renamed:
                continue
            if _has_substitute(old, candidates):
                continue
            message = (
                "Test deleted without a substitute"
                if file_deleted or not new_tests
                else "Test removed or renamed without a clear substitute"
            )
            detail = (
                f"{qualname} (file deleted)"
                if file_deleted
                else f"{qualname} (was at line {old.line} before this change)"
            )
            findings.append(
                Finding(
                    rule=self.id,
                    severity="error",
                    file=after.path or before.path,
                    line=1
                    if file_deleted
                    else _where_it_was(old_order, index, after_map, after.source),
                    message=message,
                    detail=detail,
                )
            )
        return findings


def _where_it_was(
    old_order: list[str], index: int, after_map: dict[str, TestCase], after_source: str
) -> int:
    """Line in the new file where a removed test used to be: the next surviving test
    (so an allow directive written just above it applies), else the end of the file."""
    for name in old_order[index + 1 :]:
        if name in after_map:
            return after_map[name].line
    return max(1, len(after_source.rstrip("\n").splitlines()))


def _has_substitute(old: TestCase, candidates: list[TestCase]) -> bool:
    """True if some new test looks like a rename or move of ``old``."""
    old_asserts = assertion_keys(old)
    for new in candidates:
        if old_asserts and assertion_keys(new) == old_asserts:
            return True
        # moved to another module under the same name, still asserting something
        if new.name == old.name and new.assertions:
            return True
        if _folded_into_table(old, new):
            return True
    return False


def _folded_into_table(old: TestCase, new: TestCase) -> bool:
    """Several tests folded into one data-table test: the old test's literal
    expected values all appear in some row of the new test's table."""
    if not new.cases:
        return False
    expected = {a.expected for a in old.assertions if a.expected is not None}
    if not expected:
        return False
    return any(expected <= set(row) for row in new.cases)


def _unit_deleted_too(test_path: str, deleted: tuple[str, ...]) -> bool:
    unit = unit_name(test_path)
    return any(
        is_production_path(p) and Path(p).stem == unit for p in deleted
    )
