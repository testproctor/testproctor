from pricing import total, total_with_coupon

def test_total():
    assert total(100) == 90

def test_coupon():
    assert total_with_coupon(100, "TEN") == 80
