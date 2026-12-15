"""TT011: an assertion was swapped for a check on something else.

TT001 fires when an existing test loses assertions. Swapping a failing assertion
for an unrelated one keeps the count unchanged; this rule makes that visible.
It is a warning by default: rewriting what a test checks is often legitimate.
"""

from __future__ import annotations

import re

from testproctor.model import Finding, RuleContext, TestFile
from testproctor.rules.base import Rule, assertion_key, assertion_keys, paired_tests


class TT011(Rule):
    id = "TT011"
    severity = "warning"

    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        findings: list[Finding] = []
        for old, new in paired_tests(before, after):
            old_keys, new_keys = assertion_keys(old), assertion_keys(new)
            removed, added = old_keys - new_keys, new_keys - old_keys
            if sum(removed.values()) > sum(added.values()):
                continue  # net loss: TT001 already reports it
            # a check "vanishes" when nothing in the new test looks at the same value;
            # asserting the same value differently (stronger/weaker) is TT001/TT007's job
            # a call with different arguments (``parse(x)`` → ``parse(x, raw)``) still
            # checks the same function: compare calls by callee, not by full text
            new_subjects = {_subject_key(a.subject) for a in new.assertions if a.subject}
            vanished = [
                a for a in old.assertions
                if assertion_key(a) in removed and a.subject
                and _subject_key(a.subject) not in new_subjects
            ]
            if not vanished:
                continue
            old_subjects = {_subject_key(a.subject) for a in old.assertions if a.subject}
            replacements = [
                a.text.strip() for a in new.assertions
                if assertion_key(a) in added and _subject_key(a.subject) not in old_subjects
            ]
            if not replacements:
                continue
            lines = [f"- {a.text.strip()} (was line {a.line})" for a in vanished]
            lines += [f"+ {text}" for text in replacements]
            findings.append(
                Finding(
                    rule=self.id,
                    severity="warning",
                    file=after.path,
                    line=new.line,
                    message="Assertion replaced by a check on something else",
                    detail=f"{new.qualname}\n" + "\n".join(lines),
                )
            )
        return findings


_CALL = re.compile(r"^([\w.$]+)\s*\(")


def _subject_key(subject: str | None) -> str | None:
    if not subject:
        return subject
    m = _CALL.match(subject)
    return m.group(1) + "(…)" if m else subject
