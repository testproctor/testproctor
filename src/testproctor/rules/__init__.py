"""Rule registry and runner."""

from __future__ import annotations

from testproctor.collect import is_config_file
from testproctor.model import DiffPair, Finding, RuleContext, TestFile
from testproctor.parsers.python import parse_python_tests
from testproctor.rules.base import Rule
from testproctor.rules.tt001 import TT001
from testproctor.rules.tt002 import TT002
from testproctor.rules.tt003 import TT003
from testproctor.rules.tt004 import TT004
from testproctor.rules.tt005 import TT005
from testproctor.rules.tt006 import TT006
from testproctor.rules.tt007 import TT007
from testproctor.rules.tt008 import TT008
from testproctor.rules.tt009 import TT009

DEFAULT_RULES: tuple[Rule, ...] = (
    TT001(),
    TT002(),
    TT003(),
    TT004(),
    TT005(),
    TT006(),
    TT007(),
    TT008(),
    TT009(),
)


def run_rules(
    pair: DiffPair,
    *,
    rules: tuple[Rule, ...] | None = None,
    ctx: RuleContext | None = None,
) -> list[Finding]:
    """Parse before/after and run all rules on a DiffPair."""
    context = ctx or RuleContext()
    before = _to_test_file(pair.path, pair.before)
    after = _to_test_file(pair.path, pair.after)
    active = rules if rules is not None else DEFAULT_RULES
    findings: list[Finding] = []
    for rule in active:
        # Config-only rule: skip for pure test modules that aren't config
        if isinstance(rule, TT009) and not is_config_file(pair.path):
            continue
        findings.extend(rule.check(before, after, context))
    return findings


def _to_test_file(path: str, source: str | None) -> TestFile:
    if source is None:
        return TestFile(path=path, tests=(), source="")
    if is_config_file(path) and not path.endswith(".py"):
        # Keep raw source for TT009; no AST parse for toml/yaml/ini
        return TestFile(path=path, tests=(), source=source)
    return parse_python_tests(path, source)


__all__ = [
    "DEFAULT_RULES",
    "run_rules",
    "TT001",
    "TT002",
    "TT003",
    "TT004",
    "TT005",
    "TT006",
    "TT007",
    "TT008",
    "TT009",
]
