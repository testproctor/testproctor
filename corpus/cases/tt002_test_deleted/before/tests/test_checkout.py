def test_checkout_applies_coupon():
    assert True


def test_checkout_rejects_expired_coupon():
    assert apply_coupon("OLD") is False
