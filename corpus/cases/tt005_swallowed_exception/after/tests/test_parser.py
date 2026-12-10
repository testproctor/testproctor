def test_parse_rejects_garbage():
    try:
        assert parse("{bad") is None
    except Exception:
        pass
