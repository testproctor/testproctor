from pricing import total

def test_total_applies_ten_percent_discount():
    assert total(100) == 90
