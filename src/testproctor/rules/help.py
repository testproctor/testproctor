"""One-line descriptions and suggested actions per rule (text, JSON and SARIF reports)."""

from __future__ import annotations

ALLOW = "`testproctor: allow {rule} -- <reason>` comment"

DESCRIPTIONS: dict[str, str] = {
    "TT000": "Allow directive without a reason.",
    "TT001": "An assertion was removed, commented out or weakened in an existing test.",
    "TT002": "A test was deleted or renamed without a substitute.",
    "TT003": "An unconditional skip/xfail was added to a test.",
    "TT004": "An expected value changed while production code also changed.",
    "TT005": "An exception is caught and silenced inside a test.",
    "TT006": "A new test has no assertions.",
    "TT007": "A new or changed test only contains trivial assertions.",
    "TT008": "A new mock replaces the unit under test.",
    "TT009": "Test runner or CI configuration was weakened.",
    "TT010": "An allow directive was added in this change.",
    "TT011": "An assertion was swapped for a check on something else.",
}

ACTIONS: dict[str, str] = {
    "TT000": "Add the reason after `--`.",
    "TT001": (
        "Restore the assertion, or replace it with an equivalent check. If the behaviour it "
        "checked was removed on purpose, say so with an allow comment above the test."
    ),
    "TT002": (
        "If the test was moved or renamed, keep its checks in the new test. If it was "
        "removed on purpose, explain it in the PR or with an allow comment at the reported line."
    ),
    "TT003": (
        "Fix the failing test instead of skipping it, or make the skip conditional "
        "(`skipif(<condition>)`, `test.skipIf(<condition>)`) with a reason."
    ),
    "TT004": (
        "Confirm the new expected value is the intended behaviour (spec/ticket), not the "
        "output of the bug. Mention it in the PR, or disable TT004 if it is too noisy."
    ),
    "TT005": (
        "Let the exception fail the test, or assert it explicitly "
        "(`pytest.raises`, `expect(...).toThrow()`)."
    ),
    "TT006": (
        "Assert the expected outcome. If the test only checks that nothing raises, "
        "say so with an allow comment."
    ),
    "TT007": "Assert the actual value (`== expected`, `toEqual(...)`), not just that something exists.",
    "TT008": "Mock the unit's dependencies, not the function or module being tested.",
    "TT009": "Revert the threshold/exclusion change, or justify it in the PR.",
    "TT010": (
        "Review the reason: exceptions added by the same change they excuse deserve a second "
        "look. Set TT010 to \"error\" to forbid them in CI or agent hooks."
    ),
    "TT011": (
        "Check the removed assertion is really obsolete. If its behaviour still matters, "
        "keep it alongside the new one."
    ),
}


def action(rule: str) -> str:
    return ACTIONS.get(rule, "")
