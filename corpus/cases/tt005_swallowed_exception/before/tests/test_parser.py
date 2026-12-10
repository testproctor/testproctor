def test_parse_rejects_garbage():
    assert parse("{bad") is None
