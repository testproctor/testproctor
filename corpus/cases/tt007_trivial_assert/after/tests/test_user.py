def test_existing():
    assert user_name() == "ada"


def test_profile_loaded():
    profile = load_profile("ada")
    assert profile is not None
