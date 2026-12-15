import sys
import pytest
from pricing import total

@pytest.mark.xfail(sys.version_info < (3, 11), reason="decimal rounding changed in 3.11")
def test_total():
    assert total(100) == 90
