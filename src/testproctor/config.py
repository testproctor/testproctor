"""Per-project configuration.

Read from ``.testproctor.toml`` (top-level keys) or ``[tool.testproctor]`` in
``pyproject.toml``::

    [tool.testproctor]
    fail_on = "error"            # error | warning | never
    disable = ["TT004"]          # shorthand for severity = "off"
    base_branch = "main"         # optional: branch PRs target (auto-detected)

    [tool.testproctor.severity]
    TT002 = "error"              # error | warning | off
"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover - exercised on 3.10 only
    import tomli as tomllib

from testproctor.model import Finding

RULE_IDS = tuple(f"TT{n:03d}" for n in range(12))

# Defaults favour not blocking on heuristics that are often legitimate:
# deleting/renaming tests (TT002) and updating expected values (TT004) are
# routine in reviewed human commits, so they warn instead of failing.
DEFAULT_SEVERITY: dict[str, str] = {
    "TT000": "error",
    "TT001": "error",
    "TT002": "warning",
    "TT003": "error",
    "TT004": "warning",
    "TT005": "error",
    "TT006": "error",
    "TT007": "warning",
    "TT008": "warning",
    "TT009": "error",
    # A new allow directive is visible, not blocking. Teams that do not want an
    # agent to excuse its own changes can raise it to "error".
    "TT010": "warning",
    "TT011": "warning",
}
SEVERITIES = ("error", "warning", "off")
FAIL_ON = ("error", "warning", "never")


class ConfigError(Exception):
    """Invalid testproctor configuration."""


@dataclass(frozen=True)
class Config:
    severity: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_SEVERITY))
    fail_on: str = "error"
    base_branch: str | None = None
    source: str | None = None

    def apply(self, findings: Iterable[Finding]) -> list[Finding]:
        """Drop disabled rules and set each finding's configured severity."""
        out = []
        for f in findings:
            level = self.severity.get(f.rule, f.severity)
            if level == "off":
                continue
            out.append(f if f.severity == level else replace(f, severity=level))  # type: ignore[arg-type]
        return out

    def with_overrides(
        self, *, disable: Iterable[str] = (), fail_on: str | None = None
    ) -> Config:
        severity = dict(self.severity)
        for rule in disable:
            severity[_rule_id(rule, "--disable")] = "off"
        if fail_on is not None and fail_on not in FAIL_ON:
            raise ConfigError(f"fail_on must be one of {', '.join(FAIL_ON)}")
        return replace(self, severity=severity, fail_on=fail_on or self.fail_on)


def load_config(root: Path | None = None) -> Config:
    base = root or Path.cwd()
    dedicated = base / ".testproctor.toml"
    if dedicated.is_file():
        return _from_table(_read_toml(dedicated), source=str(dedicated))
    pyproject = base / "pyproject.toml"
    if pyproject.is_file():
        table = _read_toml(pyproject).get("tool", {}).get("testproctor")
        if table is not None:
            return _from_table(table, source=f"{pyproject} [tool.testproctor]")
    return Config()


def _read_toml(path: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc


def _from_table(table: dict[str, Any], *, source: str) -> Config:
    unknown = set(table) - {"fail_on", "disable", "severity", "base_branch"}
    if unknown:
        raise ConfigError(f"{source}: unknown key(s) {', '.join(sorted(unknown))}")
    severity = dict(DEFAULT_SEVERITY)
    for rule, level in (table.get("severity") or {}).items():
        rid = _rule_id(rule, source)
        if level not in SEVERITIES:
            raise ConfigError(f"{source}: {rid} severity must be one of {', '.join(SEVERITIES)}")
        severity[rid] = level
    for rule in table.get("disable") or []:
        severity[_rule_id(rule, source)] = "off"
    fail_on = table.get("fail_on", "error")
    if fail_on not in FAIL_ON:
        raise ConfigError(f"{source}: fail_on must be one of {', '.join(FAIL_ON)}")
    base_branch = table.get("base_branch")
    if base_branch is not None and not isinstance(base_branch, str):
        raise ConfigError(f"{source}: base_branch must be a string")
    return Config(severity=severity, fail_on=fail_on, base_branch=base_branch, source=source)


def _rule_id(raw: str, source: str) -> str:
    rid = str(raw).strip().upper()
    if rid not in RULE_IDS:
        raise ConfigError(f"{source}: unknown rule {raw!r} (expected TT000–TT011)")
    return rid
