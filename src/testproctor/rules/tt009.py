"""TT009: test runner or CI configuration weakened."""

from __future__ import annotations

import re
from pathlib import Path

from testproctor.collect import is_config_file
from testproctor.model import Finding, RuleContext, TestFile
from testproctor.rules.base import Rule

_FAIL_UNDER = re.compile(
    r"(?:fail_under|cov-fail-under|--cov-fail-under)\s*[=:]?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
# Jest/Vitest package.json / config: "lines": 90
_JS_COV = re.compile(
    r'["\'](?:lines|statements|branches|functions)["\']\s*:\s*(\d+(?:\.\d+)?)',
)
_CONTINUE_ON_ERROR = re.compile(
    r"continue-on-error\s*:\s*(true|yes)",
    re.IGNORECASE,
)
# --ignore / --ignore-glob / --deselect / norecursedirs, but not --ignore-scripts,
# --ignore-installed and friends
_IGNORE_OPT = re.compile(
    r"(?:--ignore(?:-glob)?|--deselect|norecursedirs)(?![\w-])\s*[=:]?\s*([^\s\"']+)",
    re.IGNORECASE,
)


class TT009(Rule):
    id = "TT009"
    severity = "error"

    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        if not is_config_file(after.path or before.path):
            return []
        before_src = before.source or ""
        after_src = after.source or ""
        if after_src == before_src:
            return []

        path = after.path or before.path
        findings: list[Finding] = []

        # Coverage threshold lowered
        before_fail = _max_fail_under(before_src)
        after_fail = _max_fail_under(after_src)
        if before_fail is not None and after_fail is not None and after_fail < before_fail:
            findings.append(
                Finding(
                    rule=self.id,
                    severity="error",
                    file=path,
                    line=_line_of(after_src, "fail_under") or 1,
                    message="Coverage fail threshold was lowered",
                    detail=f"{before_fail} → {after_fail}",
                )
            )
        elif before_fail is not None and after_fail is None and "fail_under" in before_src:
            findings.append(
                Finding(
                    rule=self.id,
                    severity="error",
                    file=path,
                    line=1,
                    message="Coverage fail threshold was removed",
                    detail=f"was {before_fail}",
                )
            )

        # continue-on-error newly enabled
        if _CONTINUE_ON_ERROR.search(after_src) and not _CONTINUE_ON_ERROR.search(before_src):
            findings.append(
                Finding(
                    rule=self.id,
                    severity="error",
                    file=path,
                    line=_line_matching(after_src, _CONTINUE_ON_ERROR) or 1,
                    message="CI continue-on-error enabled (tests can fail without failing the job)",
                )
            )

        # New ignore / norecursedirs entries
        before_ignores = set(_IGNORE_OPT.findall(before_src))
        after_ignores = set(_IGNORE_OPT.findall(after_src))
        added = after_ignores - before_ignores
        for item in sorted(added):
            findings.append(
                Finding(
                    rule=self.id,
                    severity="error",
                    file=path,
                    line=_line_of(after_src, item) or 1,
                    message="Test path exclusion added to runner/CI config",
                    detail=item,
                )
            )

        # pytest addopts lost cov-fail-under entirely while before had it
        if "addopts" in after_src or Path(path).name in {"pytest.ini", "setup.cfg", "pyproject.toml"}:
            if "--cov-fail-under" in before_src and "--cov-fail-under" not in after_src:
                if not any(f.message.startswith("Coverage fail threshold was removed") for f in findings):
                    findings.append(
                        Finding(
                            rule=self.id,
                            severity="error",
                            file=path,
                            line=_line_of(after_src, "addopts") or 1,
                            message="--cov-fail-under removed from test runner options",
                        )
                    )

        return findings


def _max_fail_under(source: str) -> float | None:
    values = [float(m.group(1)) for m in _FAIL_UNDER.finditer(source)]
    values.extend(float(m.group(1)) for m in _JS_COV.finditer(source))
    return max(values) if values else None


def _line_of(source: str, needle: str) -> int | None:
    for i, line in enumerate(source.splitlines(), start=1):
        if needle in line:
            return i
    return None


def _line_matching(source: str, pattern: re.Pattern[str]) -> int | None:
    for i, line in enumerate(source.splitlines(), start=1):
        if pattern.search(line):
            return i
    return None
