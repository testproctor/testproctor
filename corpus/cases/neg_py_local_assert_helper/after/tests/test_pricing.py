from pricing import breakdown

def _check_breakdown(result, net):
    assert result["net"] == net
    assert result["discount"] >= 0

def test_breakdown_small():
    _check_breakdown(breakdown(10), 9)
