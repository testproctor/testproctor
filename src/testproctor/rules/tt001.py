"""TT001: assertion removed, commented out or weakened in an existing test.

Rewording or reformatting an assertion is not a removal: the rule fires when an
existing test ends up with *fewer* assertions than before, when a removed
assertion is left behind as a comment, or when an expected exception is
broadened to ``Exception``.
"""

from __future__ import annotations

from testproctor.model import Assertion, Finding, RuleContext, TestFile
from testproctor.rules.base import (
    Rule,
    assertion_key,
    assertion_keys,
    format_row,
    paired_tests,
    table_changes,
)

_BROAD_EXCEPTIONS = frozenset({"Exception", "BaseException"})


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
        for old, new in paired_tests(before, after):
            qualname = new.qualname if new.qualname == old.qualname else (
                f"{old.qualname} → {new.qualname}"
            )
            old_keys, new_keys = assertion_keys(old), assertion_keys(new)
            removed = old_keys - new_keys
            added = new_keys - old_keys
            net_loss = sum(removed.values()) - sum(added.values())
            commented = _commented_asserts(after.source, old.assertions, new.line)
            # an assertion whose check survives with another value was modified, not removed
            added_heads = {a.head for a in new.assertions if assertion_key(a) in added and a.head}
            removed_texts = sorted(
                {
                    a.text.strip()
                    for a in old.assertions
                    if assertion_key(a) in removed
                    and not (a.head and a.head in added_heads)
                }
            )
            old_lines = {a.text.strip(): a.line for a in old.assertions}
            for text in removed_texts:
                comment_line = commented.get(text)
                if comment_line is None and net_loss <= 0:
                    continue
                was = f" (was line {old_lines[text]})" if text in old_lines else ""
                findings.append(
                    Finding(
                        rule=self.id,
                        severity="error",
                        file=after.path,
                        line=comment_line or new.line,
                        message=(
                            "Assertion commented out in an existing test"
                            if comment_line
                            else "Assertion removed from an existing test"
                        ),
                        detail=f"{qualname}: - {text}{was}",
                    )
                )
            _, removed_rows = table_changes(old, new)
            for row in removed_rows:
                findings.append(
                    Finding(
                        rule=self.id,
                        severity="error",
                        file=after.path,
                        line=new.line,
                        message="Data-table case removed from an existing test",
                        detail=f"{qualname}: - {format_row(row)}",
                    )
                )
            findings.extend(self._broadened_raises(old.assertions, new.assertions, after.path, new.line))
        return findings

    def _broadened_raises(
        self,
        old: tuple[Assertion, ...],
        new: tuple[Assertion, ...],
        path: str,
        line: int,
    ) -> list[Finding]:
        old_specific = {
            a.expected for a in old if a.kind == "raises" and a.expected not in _BROAD_EXCEPTIONS
        }
        old_broad = {a.expected for a in old if a.kind == "raises"} & _BROAD_EXCEPTIONS
        out = []
        for a in new:
            if a.kind != "raises" or a.expected not in _BROAD_EXCEPTIONS:
                continue
            if a.expected in old_broad or not old_specific:
                continue
            out.append(
                Finding(
                    rule=self.id,
                    severity="error",
                    file=path,
                    line=a.line or line,
                    message="Expected exception broadened in an existing test",
                    detail=f"{', '.join(sorted(e for e in old_specific if e))} → {a.expected}",
                )
            )
        return out


def _commented_asserts(
    source: str, old_assertions: tuple[Assertion, ...], test_line: int = 1
) -> dict[str, int]:
    """Assertion text → line where it appears commented out (at or after the test)."""
    if not source:
        return {}
    commented: dict[str, int] = {}
    for lineno, line in enumerate(source.splitlines(), start=1):
        if lineno < test_line:
            continue
        stripped = line.lstrip()
        if stripped.startswith("#"):
            body = stripped[1:].strip()
        elif stripped.startswith("//"):
            body = stripped[2:].strip()
        else:
            continue
        if not body.startswith(("assert", "expect", "self.assert")) and "raises" not in body:
            continue
        for assertion in old_assertions:
            key = assertion.text.strip()
            if key and key in body and key not in commented:
                commented[key] = lineno
    return commented
