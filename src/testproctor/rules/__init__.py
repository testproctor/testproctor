"""Rule registry and runner."""

from __future__ import annotations

from testproctor.model import DiffPair, Finding, TestFile
from testproctor.parsers.python import parse_python_tests
from testproctor.rules.base import Rule
from testproctor.rules.tt001 import TT001
from testproctor.rules.tt003 import TT003
from testproctor.rules.tt006 import TT006

DEFAULT_RULES: tuple[Rule, ...] = (TT001(), TT003(), TT006())


def run_rules(
    pair: DiffPair,
    *,
    rules: tuple[Rule, ...] | None = None,
) -> list[Finding]:
    """Parse before/after and run all rules on a DiffPair."""
    before = (
        parse_python_tests(pair.path, pair.before)
        if pair.before is not None
        else TestFile(path=pair.path, tests=(), source="")
    )
    after = (
        parse_python_tests(pair.path, pair.after)
        if pair.after is not None
        else TestFile(path=pair.path, tests=(), source="")
    )
    active = rules if rules is not None else DEFAULT_RULES
    findings: list[Finding] = []
    for rule in active:
        findings.extend(rule.check(before, after))
    return findings


__all__ = ["DEFAULT_RULES", "run_rules", "TT001", "TT003", "TT006"]
