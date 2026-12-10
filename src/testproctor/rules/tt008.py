"""TT008: mock of the unit under test."""

from __future__ import annotations

from testproctor.model import Finding, RuleContext, TestFile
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
        findings: list[Finding] = []
        imports = set(after.imported_modules)
        for test in after.tests:
            imports |= set(test.imported_modules)
            for mock in test.mocks:
                if _mocks_imported_unit(mock.target, imports):
                    findings.append(
                        Finding(
                            rule=self.id,
                            severity="warning",
                            file=after.path,
                            line=mock.line,
                            message="Mock of a module imported by the test (possible unit under test)",
                            detail=f"{test.qualname}: patch({mock.target!r})",
                        )
                    )
        return findings


def _mocks_imported_unit(target: str, imports: set[str]) -> bool:
    """True if patch/mock target matches or is under an imported module path."""
    ignore_prefixes = (
        "builtins.",
        "os.",
        "sys.",
        "pathlib.",
        "requests.",
        "urllib.",
        "http.",
        "json.",
        "time.",
        "datetime.",
        "subprocess.",
        "node:",
        "fs",
        "path",
    )
    if target.startswith(ignore_prefixes) or target in {"fs", "path", "http", "https"}:
        return False

    norm_target = target.lstrip("./")
    for mod in imports:
        if mod.startswith(("pytest", "unittest", "mock", "unittest.mock", "vitest", "jest")):
            continue
        norm_mod = mod.lstrip("./")
        if target == mod or target.startswith(mod + "."):
            return True
        if norm_target == norm_mod or norm_target.startswith(norm_mod + "."):
            return True
        leaf = norm_mod.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        if leaf and (norm_target == leaf or norm_target.startswith(leaf + ".")):
            root = norm_mod.split("/", 1)[0].split(".", 1)[0]
            if root and (norm_target == norm_mod or norm_target.startswith(root)):
                return True
    return False
