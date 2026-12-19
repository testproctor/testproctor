"""Suppression directives: ``# testproctor: allow TT001 -- reason``.

JS/TS files use ``// testproctor: allow TT001 -- reason``.

A directive silences matching findings on its own line or the line below. A
directive that is *added in the change being checked* still silences them, but
is reported as TT010 so that a reviewer sees every new exception — including
ones written by the coding agent whose work is being checked.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from testproctor.model import Finding

SUPPRESS_RE = re.compile(
    r"testproctor:\s*allow\s+(?P<rules>TT\d{3}(?:\s*,\s*TT\d{3})*)"
    r"(?:\s*--\s*(?P<reason>.*))?$",
    re.IGNORECASE,
)
MIN_REASON_LEN = 3
_COMMENT_RE = re.compile(r"(?:#|//)\s*(testproctor:.*)$", re.IGNORECASE)


@dataclass(frozen=True)
class Directive:
    line: int
    rules: frozenset[str]
    reason: str

    @property
    def has_reason(self) -> bool:
        return len(self.reason) >= MIN_REASON_LEN

    @property
    def key(self) -> tuple[frozenset[str], str]:
        return self.rules, self.reason


def parse_directives(source: str) -> list[Directive]:
    out = []
    for idx, line in enumerate(source.splitlines(), start=1):
        found = _COMMENT_RE.search(line)
        if not found:
            continue
        match = SUPPRESS_RE.search(found.group(1).strip())
        if not match:
            continue
        rules = frozenset(r.strip().upper() for r in match.group("rules").split(","))
        out.append(Directive(idx, rules, (match.group("reason") or "").strip()))
    return out


def apply_suppressions(
    source: str,
    file: str,
    findings: list[Finding],
    *,
    before_source: str | None = None,
) -> list[Finding]:
    """Drop findings suppressed with a valid reason; flag directives without
    reason (TT000) and directives added in this change (TT010)."""
    directives = parse_directives(source)
    by_line = {d.line: d for d in directives}

    kept: list[Finding] = []
    for finding in findings:
        if finding.file != file:
            kept.append(finding)
            continue
        directive = next(
            (
                by_line[c]
                for c in (finding.line, finding.line - 1)
                if c in by_line and finding.rule in by_line[c].rules and by_line[c].has_reason
            ),
            None,
        )
        if directive is None:
            kept.append(finding)

    for d in directives:
        if not d.has_reason:
            kept.append(
                Finding(
                    rule="TT000",
                    severity="error",
                    file=file,
                    line=d.line,
                    message=(
                        f"Allow directive without reason ({', '.join(sorted(d.rules))}): "
                        "add why after `--`, e.g. "
                        "`# testproctor: allow TT001 -- intentional removal`"
                    ),
                )
            )

    # Directives that did not exist before this change (same rules + reason).
    previous = Counter(d.key for d in parse_directives(before_source or ""))
    for d in directives:
        if not d.has_reason:
            continue
        if previous[d.key]:
            previous[d.key] -= 1
            continue
        kept.append(
            Finding(
                rule="TT010",
                severity="warning",
                file=file,
                line=d.line,
                message="Exception added in this change",
                detail=f"allow {', '.join(sorted(d.rules))} -- {d.reason}",
            )
        )
    return kept
