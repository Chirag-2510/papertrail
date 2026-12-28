from uuid import uuid4

from papertrail.auth import create_access_token, hash_password, verify_password


def test_password_hash_and_token_creation() -> None:
    hashed = hash_password("correct-horse-battery-staple")

    assert verify_password("correct-horse-battery-staple", hashed)
    assert not verify_password("wrong-password", hashed)
    assert create_access_token(uuid4()).count(".") == 2

