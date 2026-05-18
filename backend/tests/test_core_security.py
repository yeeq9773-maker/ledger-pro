import pytest
from app.core.security import hash_password, verify_password, create_access_token, decode_access_token

def test_hash_password_is_not_plaintext():
    h = hash_password("secret123")
    assert h != "secret123"
    assert len(h) > 20

def test_verify_password_correct():
    h = hash_password("secret123")
    assert verify_password("secret123", h) is True

def test_verify_password_wrong():
    h = hash_password("secret123")
    assert verify_password("wrong", h) is False

def test_create_and_decode_access_token():
    token = create_access_token({"sub": "user-id-123", "role": "admin"})
    payload = decode_access_token(token)
    assert payload["sub"] == "user-id-123"
    assert payload["role"] == "admin"

def test_decode_invalid_token_raises():
    from jose import JWTError
    with pytest.raises(JWTError):
        decode_access_token("not.a.valid.token")
