from pricing import breakdown

def test_breakdown():
    assert breakdown(100) == {
        "net": 90,
        "discount": 10,
        "currency": "EUR",
    }
