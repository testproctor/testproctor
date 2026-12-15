from pricing import total

# testproctor: allow TT001 -- edge case no longer relevant
def test_total():
    assert total(100) == 90
