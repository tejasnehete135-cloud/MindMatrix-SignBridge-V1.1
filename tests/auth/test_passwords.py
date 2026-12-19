from backend.auth.passwords import hash_password, needs_rehash, verify_password


def test_hash_differs_and_verify():
    first = hash_password("password-one")
    second = hash_password("password-one")
    assert first != second
    assert verify_password(first, "password-one")
    assert not verify_password(first, "wrong-password")


def test_long_password_rejected():
    try:
        hash_password("x" * 129)
    except ValueError:
        return
    raise AssertionError("Expected ValueError")


def test_needs_rehash():
    assert isinstance(needs_rehash(hash_password("password-one")), bool)
