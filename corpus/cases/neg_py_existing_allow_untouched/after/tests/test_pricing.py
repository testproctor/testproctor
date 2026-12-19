from pricing import load_rules, total

# testproctor: allow TT007 -- smoke test for the rules loader
def test_rules_load():
    assert load_rules() is not None

def test_total():
    assert total(100) == 90
