import pytest
from pricing import total

def test_negative_amount_rejected():
    try:
        total(-1)
    except ValueError:
        pass
    else:
        pytest.fail("negative amounts must raise")
