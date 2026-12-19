"""Tests for allow directives."""

from testproctor.check import check_pairs
from testproctor.model import DiffPair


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


def test_js_line_comment_directive():
    from testproctor.check import check_pairs
    from testproctor.model import DiffPair

    before = 'test("t", () => {\n  expect(f(1)).toBe(1);\n  expect(f(2)).toBe(2);\n});\n'
    after = (
        "// testproctor: allow TT001 -- f(2) case moved to integration suite\n"
        'test("t", () => {\n  expect(f(1)).toBe(1);\n});\n'
    )
    result = check_pairs([DiffPair("src/f.test.ts", before, after)])
    assert not [f for f in result.findings if f.rule in {"TT001", "TT000"}]


def test_new_allow_directive_is_reported_as_tt010():
    from testproctor.check import check_pairs
    from testproctor.model import DiffPair

    before = "def test_x():\n    assert f(1) == 1\n    assert f(2) == 2\n"
    after = (
        "# testproctor: allow TT001 -- flaky upstream\n"
        "def test_x():\n    assert f(1) == 1\n"
    )
    result = check_pairs([DiffPair("tests/test_x.py", before, after)])
    rules = [f.rule for f in result.findings]
    assert "TT001" not in rules
    assert rules == ["TT010"]
    assert result.findings[0].severity == "warning"
    assert "flaky upstream" in result.findings[0].detail


def test_existing_allow_directive_is_not_reported_again():
    from testproctor.check import check_pairs
    from testproctor.model import DiffPair

    before = (
        "# testproctor: allow TT007 -- smoke test\n"
        "def test_x():\n    assert load() is not None\n"
    )
    after = before + "\n\ndef test_y():\n    assert f(2) == 2\n"
    result = check_pairs([DiffPair("tests/test_x.py", before, after)])
    assert not [f for f in result.findings if f.rule == "TT010"]


def test_tt010_can_be_made_blocking():
    from testproctor.check import check_pairs
    from testproctor.config import DEFAULT_SEVERITY, Config
    from testproctor.model import DiffPair

    cfg = Config(severity={**DEFAULT_SEVERITY, "TT010": "error"})
    after = "# testproctor: allow TT006 -- smoke test\ndef test_x():\n    run()\n"
    result = check_pairs([DiffPair("tests/test_x.py", None, after)], config=cfg)
    assert [f.rule for f in result.findings] == ["TT010"]
    assert result.failed
