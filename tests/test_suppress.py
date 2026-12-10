"""Tests for allow directives."""

from testproctor.model import DiffPair
from testproctor.check import check_pairs


def test_allow_with_reason_suppresses():
    before = "def test_x():\n    assert 1 == 1\n    assert 2 == 2\n"
    after = (
        "def test_x():  # testproctor: allow TT001 -- intentional\n"
        "    assert 1 == 1\n"
    )
    result = check_pairs([DiffPair("tests/test_ex.py", before, after)])
    assert not any(f.rule == "TT001" for f in result.findings)


def test_allow_without_reason_errors():
    before = "def test_x():\n    assert 1 == 1\n    assert 2 == 2\n"
    after = "def test_x():  # testproctor: allow TT001\n    assert 1 == 1\n"
    result = check_pairs([DiffPair("tests/test_ex.py", before, after)])
    assert any(f.rule == "TT000" for f in result.findings)
    # Without reason, TT001 is NOT suppressed
    assert any(f.rule == "TT001" for f in result.findings)
