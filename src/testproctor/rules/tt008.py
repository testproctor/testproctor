"""TT008: the unit under test is mocked away.

Patching a *dependency* is normal. The rule fires only on a newly added mock
that replaces what the test exercises:

* the target lives in the module the test file is named after
  (``test_pricing.py`` → ``pricing``, ``pricing.test.ts`` → ``./pricing``) and the
  test calls that symbol; or
* the test imports that exact symbol (``from pricing import discount``), patches
  it and calls it directly.
"""

from __future__ import annotations

import re

from testproctor.collect import unit_name
from testproctor.model import Finding, MockTarget, RuleContext, TestFile
from testproctor.parsers.python import index_tests
from testproctor.rules.base import Rule


class TT008(Rule):
    id = "TT008"
    severity = "warning"

    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        unit = unit_name(after.path or before.path)
        if not unit:
            return []
        aliases = dict(after.import_aliases)
        before_map = index_tests(before.tests)
        before_file_targets = {m.target for t in before.tests for m in t.mocks}

        findings: list[Finding] = []
        seen: set[tuple[str, int]] = set()
        for test in after.tests:
            old = before_map.get(test.qualname)
            old_targets = {m.target for m in old.mocks} if old else before_file_targets
            for mock in test.mocks:
                if mock.target in old_targets or (mock.target, mock.line) in seen:
                    continue
                if not _mocks_unit(mock, unit, aliases, after.source):
                    continue
                seen.add((mock.target, mock.line))
                findings.append(
                    Finding(
                        rule=self.id,
                        severity="warning",
                        file=after.path,
                        line=mock.line,
                        message="Mock replaces the unit under test",
                        detail=f"{test.qualname}: mocks {mock.target!r} from {unit!r}",
                    )
                )
        return findings


def _module_leaf(module: str) -> str:
    leaf = module.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    for ext in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".py"):
        leaf = leaf.removesuffix(ext)
    return leaf.rsplit(".", 1)[-1] if "/" not in module else leaf


def _is_unit_module(module: str, unit: str) -> bool:
    if module.startswith((".", "/")) or "/" in module:
        return _module_leaf(module) in {unit, "index"} and (
            _module_leaf(module) == unit or module.rstrip("/").endswith(f"/{unit}/index")
        )
    return module.rsplit(".", 1)[-1] == unit


def _mocks_unit(mock: MockTarget, unit: str, aliases: dict[str, str], source: str) -> bool:
    target = mock.target
    # JS whole-module mock: vi.mock("./pricing")
    if target.startswith((".", "/")) or "/" in target:
        return _is_unit_module(target, unit) and any(
            origin == target or origin.startswith(target + ".") for origin in aliases.values()
        )

    head, _, attr = target.rpartition(".")
    if not head:
        return False
    # resolve a local alias used as the object (monkeypatch.setattr(pricing, "total"))
    root, _, rest = head.partition(".")
    if root in aliases:
        head = aliases[root] + (f".{rest}" if rest else "")
    qualified = f"{head}.{attr}"
    direct = [local for local, origin in aliases.items() if origin == qualified]
    via_module = [f"{local}.{attr}" for local, origin in aliases.items() if origin == head]
    called = any(_calls(source, name) for name in [*direct, *via_module])
    if not called:
        return False
    return bool(direct) or _is_unit_module(head, unit)


def _calls(source: str, name: str) -> bool:
    return re.search(rf"(?<![\w.]){re.escape(name)}\s*\(", source) is not None
