"""Suppression directives: ``# testproctor: allow TT001 -- reason``."""

from __future__ import annotations

import re

from testproctor.model import Finding

SUPPRESS_RE = re.compile(
    r"testproctor:\s*allow\s+(?P<rules>TT\d{3}(?:\s*,\s*TT\d{3})*)"
    r"(?:\s*--\s*(?P<reason>.*))?$",
    re.IGNORECASE,
)
MIN_REASON_LEN = 3


def apply_suppressions(source: str, file: str, findings: list[Finding]) -> list[Finding]:
    """Drop findings suppressed with a valid reason; flag directives without reason."""
    lines = source.splitlines()
    directives: dict[int, tuple[set[str], bool]] = {}
    for idx, line in enumerate(lines, start=1):
        parsed = _parse_directive(line)
        if parsed:
            directives[idx] = parsed

    kept: list[Finding] = []
    for finding in findings:
        if finding.file != file:
            kept.append(finding)
            continue
        suppressed = False
        for candidate in (finding.line, finding.line - 1):
            directive = directives.get(candidate)
            if directive and finding.rule in directive[0] and directive[1]:
                suppressed = True
                break
        if not suppressed:
            kept.append(finding)

    for line_no, (rules, has_reason) in directives.items():
        if not has_reason:
            kept.append(
                Finding(
                    rule="TT000",
                    severity="error",
                    file=file,
                    line=line_no,
                    message=(
                        f"Allow directive without reason ({', '.join(sorted(rules))}): "
                        "add why after `--`, e.g. "
                        "`# testproctor: allow TT001 -- intentional removal`"
                    ),
                )
            )
    return kept


def _parse_directive(line: str) -> tuple[set[str], bool] | None:
    # Look inside comments
    if "#" not in line:
        return None
    comment = line.split("#", 1)[1].strip()
    match = SUPPRESS_RE.search(comment)
    if not match:
        return None
    rules = {r.strip().upper() for r in match.group("rules").split(",")}
    reason = (match.group("reason") or "").strip()
    return rules, len(reason) >= MIN_REASON_LEN
