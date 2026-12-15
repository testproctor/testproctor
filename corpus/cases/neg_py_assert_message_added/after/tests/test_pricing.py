from pricing import total

def test_total():
    assert total(100) == 90, "10% discount expected"
