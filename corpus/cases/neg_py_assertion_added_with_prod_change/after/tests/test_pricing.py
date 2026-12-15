from pricing import total

def test_total():
    assert total(100) == 90
    assert total(0) == 0
