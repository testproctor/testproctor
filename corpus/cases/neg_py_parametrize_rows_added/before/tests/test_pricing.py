import pytest
from pricing import total

@pytest.mark.parametrize("amount, expected", [(100, 90)])
def test_total(amount, expected):
    assert total(amount) == expected
