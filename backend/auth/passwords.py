from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def validate_password(password):
    return isinstance(password, str) and 8 <= len(password) <= 128


def hash_password(password):
    if not validate_password(password):
        raise ValueError("Password must be 8 to 128 characters.")
    return _hasher.hash(password)


def verify_password(password_hash, password):
    if not isinstance(password_hash, str) or not isinstance(password, str):
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, ValueError):
        return False


def needs_rehash(password_hash):
    return isinstance(password_hash, str) and _hasher.check_needs_rehash(password_hash)
