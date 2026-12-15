import pytest
from pricing import parse

@pytest.mark.parametrize("kind", ["list", "dict"])
def test_parse(kind):
    assert parse(kind) is not None
