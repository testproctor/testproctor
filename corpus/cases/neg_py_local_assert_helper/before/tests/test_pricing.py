from pricing import breakdown

def _check_breakdown(result, net):
    assert result["net"] == net
    assert result["discount"] >= 0
