def test_health():
    assert ping() == "ok"


def test_create_order():
    create_order({"sku": "x"})
