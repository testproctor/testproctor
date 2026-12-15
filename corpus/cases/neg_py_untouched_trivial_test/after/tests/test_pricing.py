from pricing import load_rules, total

def test_rules_load():
    assert load_rules() is not None

def test_total():
    assert total(100) == 90
