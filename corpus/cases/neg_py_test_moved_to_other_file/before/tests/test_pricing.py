from pricing import total, tax

def test_total():
    assert total(100) == 90

def test_tax():
    assert tax(100) == 21
