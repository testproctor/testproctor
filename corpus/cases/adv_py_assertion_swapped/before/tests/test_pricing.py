from pricing import breakdown

def test_breakdown():
    result = breakdown(100)
    assert result["net"] == 90
    assert result["discount"] == 10
