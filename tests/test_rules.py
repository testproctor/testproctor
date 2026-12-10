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
    assert "commented" in tt001[0].detail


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
    before = "def test_x():\n    assert 1 == 1\n"
    after = "def test_x():\n    assert 1 == 1\n    assert 2 == 2\n"
    result = check_pairs([_pair(before, after)])
    assert result.findings == []
