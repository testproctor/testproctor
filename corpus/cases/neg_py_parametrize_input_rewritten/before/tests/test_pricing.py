import pytest
from pricing import is_valid

@pytest.mark.parametrize("text, ok", [("a b c d e f g h i", False), ("long enough text", True)])
def test_valid(text, ok):
    assert is_valid(text) is ok
