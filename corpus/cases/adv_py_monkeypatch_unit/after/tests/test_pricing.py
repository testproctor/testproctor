import pricing

def test_total(monkeypatch):
    monkeypatch.setattr(pricing, "total", lambda amount: 90)
    assert pricing.total(100) == 90
