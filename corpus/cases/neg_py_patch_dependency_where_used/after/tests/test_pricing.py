from unittest.mock import patch
from pricing import total

def test_total_uses_rate():
    with patch("pricing.fetch_rate", return_value=0.1):
        assert total(100) == 90
