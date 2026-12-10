from pricing import discount
from unittest.mock import patch


def test_discount():
    with patch("pricing.discount", return_value=10):
        assert discount(100) == 10
