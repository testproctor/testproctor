from pricing import breakdown

def test_breakdown():
    result = breakdown(100)
    assert result["net"] == 90
    assert "currency" in result
