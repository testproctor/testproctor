def test_login_rejects_bad_password():
    assert login("ada", "wrong") is False
