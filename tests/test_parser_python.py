"""Tests for the pytest AST parser."""

from testproctor.parsers.python import parse_python_tests


def test_parses_function_asserts_and_raises():
    source = '''
import pytest

def test_add():
    assert 1 + 1 == 2
    with pytest.raises(ValueError):
        int("x")
'''
    tf = parse_python_tests("tests/test_sample.py", source)
    assert len(tf.tests) == 1
    case = tf.tests[0]
    assert case.qualname == "test_add"
    kinds = {a.kind for a in case.assertions}
    assert "assert" in kinds
    assert "raises" in kinds


def test_parses_class_methods():
    source = '''
class TestMath:
    def test_mul(self):
        assert 2 * 3 == 6

    def helper(self):
        pass
'''
    tf = parse_python_tests("t.py", source)
    assert [t.qualname for t in tf.tests] == ["TestMath.test_mul"]


def test_parses_skip_decorators():
    source = '''
import pytest

@pytest.mark.skip
def test_a():
    assert True

@pytest.mark.skipif(True, reason="nope")
def test_b():
    assert True

@pytest.mark.skipif(False, reason="ok")
def test_c():
    assert True
'''
    tf = parse_python_tests("t.py", source)
    by_name = {t.qualname: t for t in tf.tests}
    assert any(s.unconditional for s in by_name["test_a"].skips)
    assert any(s.kind == "skipif" and s.unconditional for s in by_name["test_b"].skips)
    assert all(not s.unconditional for s in by_name["test_c"].skips if s.kind == "skipif")


def test_syntax_error_returns_empty():
    tf = parse_python_tests("t.py", "def test_bad(\n")
    assert tf.tests == ()
