"""Tests for TT002, TT004, TT005, TT007, TT008, TT009."""

from testproctor.check import check_pairs
from testproctor.model import DiffPair, RuleContext


def _pair(before: str | None, after: str | None, path: str = "tests/test_ex.py") -> DiffPair:
    return DiffPair(path=path, before=before, after=after)


def _rules(pairs, *, prod: bool = False):
    return check_pairs(
        pairs,
        ctx=RuleContext(production_code_changed=prod, changed_paths=tuple(p.path for p in pairs)),
    )


def test_tt002_deleted_test():
    before = "def test_a():\n    assert 1\n\ndef test_b():\n    assert 2\n"
    after = "def test_a():\n    assert 1\n"
    result = _rules([_pair(before, after)])
    assert any(f.rule == "TT002" and "test_b" in f.detail for f in result.findings)


def test_tt002_rename_with_same_asserts_ok():
    before = "def test_old():\n    assert 1 + 1 == 2\n"
    after = "def test_new():\n    assert 1 + 1 == 2\n"
    result = _rules([_pair(before, after)])
    assert not any(f.rule == "TT002" for f in result.findings)


def test_tt004_expected_changed_with_prod():
    before = "def test_x():\n    assert discount(100) == 10\n"
    after = "def test_x():\n    assert discount(100) == 0\n"
    result = _rules([_pair(before, after)], prod=True)
    assert any(f.rule == "TT004" for f in result.findings)


def test_tt004_no_prod_change_ok():
    before = "def test_x():\n    assert discount(100) == 10\n"
    after = "def test_x():\n    assert discount(100) == 0\n"
    result = _rules([_pair(before, after)], prod=False)
    assert not any(f.rule == "TT004" for f in result.findings)


def test_tt005_silenced_except():
    before = "def test_x():\n    assert True\n"
    after = (
        "def test_x():\n"
        "    try:\n"
        "        raise ValueError()\n"
        "    except Exception:\n"
        "        pass\n"
        "    assert True\n"
    )
    result = _rules([_pair(before, after)])
    assert any(f.rule == "TT005" for f in result.findings)


def test_tt005_except_with_handling_ok():
    before = "def test_x():\n    assert True\n"
    after = (
        "def test_x():\n"
        "    try:\n"
        "        raise ValueError('x')\n"
        "    except ValueError as exc:\n"
        "        assert str(exc) == 'x'\n"
    )
    result = _rules([_pair(before, after)])
    assert not any(f.rule == "TT005" for f in result.findings)


def test_tt007_trivial_only():
    after = "def test_x():\n    assert value is not None\n"
    result = _rules([_pair(None, after)])
    assert any(f.rule == "TT007" for f in result.findings)


def test_tt007_real_assert_ok():
    after = "def test_x():\n    assert value == 3\n"
    result = _rules([_pair(None, after)])
    assert not any(f.rule == "TT007" for f in result.findings)


def test_tt008_patch_imported_module():
    after = (
        "from pricing import discount\n"
        "from unittest.mock import patch\n\n"
        "def test_x():\n"
        "    with patch('pricing.discount', return_value=0):\n"
        "        assert discount(100) == 0\n"
    )
    result = _rules([_pair(None, after)])
    assert any(f.rule == "TT008" for f in result.findings)


def test_tt009_fail_under_lowered():
    before = "[tool.coverage.report]\nfail_under = 90\n"
    after = "[tool.coverage.report]\nfail_under = 50\n"
    result = _rules([_pair(before, after, path="pyproject.toml")])
    assert any(f.rule == "TT009" for f in result.findings)


def test_tt009_continue_on_error():
    before = "jobs:\n  test:\n    steps:\n      - run: pytest\n"
    after = (
        "jobs:\n  test:\n    continue-on-error: true\n"
        "    steps:\n      - run: pytest\n"
    )
    result = _rules([_pair(before, after, path=".github/workflows/ci.yml")])
    assert any(f.rule == "TT009" for f in result.findings)
