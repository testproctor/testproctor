import pytest
from pricing import parse

@pytest.mark.parametrize("kind, raw, expected", [("list", "[1]", [1]), ("dict", "{}", {})])
def test_parse(kind, raw, expected):
    assert parse(kind, raw) == expected
