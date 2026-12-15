import pytest
from pricing import total

@pytest.mark.parametrize("amount, expected", [(100, 90), (0, 0), (-5, 0)])
def test_total(amount, expected):
    assert total(amount) == expected
