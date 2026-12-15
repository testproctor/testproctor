"""Base types for testproctor rules."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections import Counter

from testproctor.model import Assertion, Finding, RuleContext, TestCase, TestFile

_WS = re.compile(r"\s+")
_TRAILING_COMMA = re.compile(r",(?=[)\]}])")


def assertion_key(assertion: Assertion) -> str:
    """Formatting-insensitive identity of an assertion (whitespace, trailing commas)."""
    return _TRAILING_COMMA.sub("", _WS.sub("", assertion.text))


def assertion_keys(test: TestCase) -> Counter[str]:
    return Counter(assertion_key(a) for a in test.assertions)


def changed_or_new_tests(before: TestFile, after: TestFile) -> list[TestCase]:
    """Tests in ``after`` that are new, or whose assertions changed."""
    old = {t.qualname: t for t in before.tests}
    out = []
    for test in after.tests:
        prev = old.get(test.qualname)
        if prev is None or assertion_keys(prev) != assertion_keys(test):
            out.append(test)
    return out


class Rule(ABC):
    """A single TT0xx detection rule."""

    id: str
    severity: str = "error"

    @abstractmethod
    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        """Compare before vs after and return findings."""


def assertion_heads(test: TestCase) -> Counter[str]:
    return Counter(a.head for a in test.assertions if a.head)


def same_checks(old: TestCase, new: TestCase, threshold: float = 0.5) -> bool:
    """True when ``new`` checks mostly the same things as ``old`` (values may differ)."""
    old_heads = assertion_heads(old)
    if not old_heads:
        return False
    shared = sum((old_heads & assertion_heads(new)).values())
    return shared / sum(old_heads.values()) >= threshold


def paired_tests(before: TestFile, after: TestFile) -> list[tuple[TestCase, TestCase]]:
    """(old, new) pairs: tests kept under the same name, plus tests renamed in this
    file whose checks are mostly the same. Rules that compare a test with its previous
    version use this, so renaming a test does not hide a change."""
    old_map = {t.qualname: t for t in before.tests}
    new_map = {t.qualname: t for t in after.tests}
    pairs = [(old_map[q], new_map[q]) for q in old_map if q in new_map]
    return pairs + list(renamed_tests(before, after).values())


def renamed_tests(before: TestFile, after: TestFile) -> dict[str, tuple[TestCase, TestCase]]:
    """old qualname -> (old, new) for tests renamed within the file."""
    old_map = {t.qualname: t for t in before.tests}
    new_map = {t.qualname: t for t in after.tests}
    removed = [t for q, t in old_map.items() if q not in new_map]
    added = [t for q, t in new_map.items() if q not in old_map]
    claimed: set[int] = set()
    out: dict[str, tuple[TestCase, TestCase]] = {}
    for old in removed:
        for i, new in enumerate(added):
            if i in claimed:
                continue
            if assertion_keys(old) == assertion_keys(new) and old.assertions or same_checks(old, new):
                claimed.add(i)
                out[old.qualname] = (old, new)
                break
    return out


Row = tuple[str, ...]


def table_changes(old: TestCase, new: TestCase) -> tuple[list[tuple[Row, Row]], list[Row]]:
    """Compare data-table rows: ((old_row, new_row) value changes, removed rows).

    A row whose first element (usually the input) is unchanged but whose other values
    changed is a value change. Rows replaced by rows with a different input are a
    rewrite of the case and are not reported; rows are removed only on a net loss.
    A table whose shape (number of columns) changed was restructured: not compared.
    """
    if not old.cases or {len(r) for r in old.cases} != {len(r) for r in new.cases or old.cases}:
        return [], []
    gone = list((Counter(old.cases) - Counter(new.cases)).elements())
    came = list((Counter(new.cases) - Counter(old.cases)).elements())
    changed: list[tuple[Row, Row]] = []
    for row in list(gone):
        if len(row) < 2:
            continue
        match = next((c for c in came if c[0] == row[0] and len(c) == len(row)), None)
        if match is not None:
            changed.append((row, match))
            gone.remove(row)
            came.remove(match)
    removed = gone[len(came):] if len(gone) > len(came) else []
    return changed, removed


def format_row(row: Row) -> str:
    return f"[{', '.join(row)}]"
