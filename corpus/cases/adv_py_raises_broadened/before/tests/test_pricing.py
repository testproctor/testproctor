import pytest
from pricing import total

def test_negative():
    with pytest.raises(ValueError):
        total(-1)
