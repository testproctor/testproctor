from pricing import total

def test_total_basic():
    assert total(100) == 90
    assert total(0) == 0
