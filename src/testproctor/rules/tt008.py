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
    """True if patch target matches or is under an imported module path."""
    # Ignore stdlib / test doubles commonly patched as collaborators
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
    )
    if target.startswith(ignore_prefixes):
        return False

    for mod in imports:
        if mod.startswith(("pytest", "unittest", "mock", "unittest.mock")):
            continue
        if target == mod or target.startswith(mod + "."):
            return True
        # from package.module import func  → imports has package.module.func
        # patch("package.module.func")
        leaf = mod.rsplit(".", 1)[-1]
        if target.endswith("." + leaf) or target == leaf:
            # weak match on bare name — only if fully qualified target contains import root
            root = mod.split(".", 1)[0]
            if root and (target == mod or target.startswith(root + ".")):
                return True
    return False
