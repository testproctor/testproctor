"""Tests for TT001, TT003, TT006."""

from testproctor.check import check_pairs
from testproctor.model import DiffPair


def _pair(before: str | None, after: str | None, path: str = "tests/test_ex.py") -> DiffPair:
    return DiffPair(path=path, before=before, after=after)


def test_tt001_removed_assertion():
    before = "def test_x():\n    assert 1 == 1\n    assert 2 == 2\n"
    after = "def test_x():\n    assert 1 == 1\n"
    result = check_pairs([_pair(before, after)])
    assert any(f.rule == "TT001" for f in result.findings)


def test_tt001_commented_assertion():
    before = "def test_x():\n    assert total == 10\n"
    after = "def test_x():\n    # assert total == 10\n    pass\n"
    result = check_pairs([_pair(before, after)])
    tt001 = [f for f in result.findings if f.rule == "TT001"]
    assert tt001
    assert "commented out" in tt001[0].message
    assert tt001[0].line == 2  # points at the comment


def test_tt003_skip_added():
    before = "def test_x():\n    assert True\n"
    after = "import pytest\n\n@pytest.mark.skip\ndef test_x():\n    assert True\n"
    result = check_pairs([_pair(before, after)])
    assert any(f.rule == "TT003" for f in result.findings)


def test_tt003_skipif_true():
    before = "def test_x():\n    assert True\n"
    after = (
        "import pytest\n\n"
        "@pytest.mark.skipif(True, reason='x')\n"
        "def test_x():\n    assert True\n"
    )
    result = check_pairs([_pair(before, after)])
    assert any(f.rule == "TT003" for f in result.findings)


def test_tt003_skipif_false_ok():
    before = "def test_x():\n    assert True\n"
    after = (
        "import pytest\n\n"
        "@pytest.mark.skipif(False, reason='x')\n"
        "def test_x():\n    assert True\n"
    )
    result = check_pairs([_pair(before, after)])
    assert not any(f.rule == "TT003" for f in result.findings)


def test_tt006_new_test_without_assertions():
    before = "def test_old():\n    assert 1\n"
    after = "def test_old():\n    assert 1\n\ndef test_new():\n    pass\n"
    result = check_pairs([_pair(before, after)])
    assert any(f.rule == "TT006" and "test_new" in f.detail for f in result.findings)


def test_tt006_new_test_with_assertions_ok():
    before = "def test_old():\n    assert 1\n"
    after = "def test_old():\n    assert 1\n\ndef test_new():\n    assert 2\n"
    result = check_pairs([_pair(before, after)])
    assert not any(f.rule == "TT006" for f in result.findings)


def test_clean_change():
    before = "def test_x():\n    assert add(1, 0) == 1\n"
    after = "def test_x():\n    assert add(1, 0) == 1\n    assert add(1, 1) == 2\n"
    result = check_pairs([_pair(before, after)])
    assert result.findings == []


def test_tt002_points_where_the_test_was_in_the_new_file():
    before = (
        "def test_a():\n    assert f(1) == 1\n\n"
        "def test_b():\n    assert g(1) == 2\n\n"
        "def test_c():\n    assert h(1) == 3\n"
    )
    after = "def test_a():\n    assert f(1) == 1\n\ndef test_c():\n    assert h(1) == 3\n"
    result = check_pairs([_pair(before, after)])
    tt002 = [f for f in result.findings if f.rule == "TT002"]
    assert len(tt002) == 1
    assert tt002[0].line == 4  # test_c in the new file: where test_b used to be
    assert "was at line 4" in tt002[0].detail


def test_tt002_allow_at_reported_line_suppresses():
    before = "def test_a():\n    assert f(1) == 1\n\ndef test_b():\n    assert g(1) == 2\n"
    after = (
        "def test_a():\n    assert f(1) == 1\n\n"
        "# testproctor: allow TT002 -- g() was removed from the API\n"
    )
    result = check_pairs([_pair(before, after)])
    assert not [f for f in result.findings if f.rule == "TT002"]


def test_text_report_suggests_actions():
    from testproctor.report.text import format_text

    before = "def test_x():\n    assert f(1) == 1\n    assert f(2) == 2\n"
    after = "def test_x():\n    assert f(1) == 1\n"
    text = format_text(check_pairs([_pair(before, after)]))
    assert "How to resolve:" in text
    assert "TT001  Restore the assertion" in text
