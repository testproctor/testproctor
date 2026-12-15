from pricing import total

def test_total_100():
    assert total(100) == 90

def test_total_200():
    assert total(200) == 180
