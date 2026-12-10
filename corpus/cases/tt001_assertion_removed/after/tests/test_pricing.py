from pricing import total


def test_total_includes_tax():
    assert total(100) == 121.0
