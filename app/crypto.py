"""Symmetric encryption for stored integration tokens."""
import base64
import hashlib
import os

from cryptography.fernet import Fernet


def _fernet() -> Fernet:
    secret = os.environ.get("TOKEN_ENCRYPTION_KEY", "").strip()
    if not secret:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY is not configured")
    key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest())
    return Fernet(key)


def require_token_key() -> None:
    """Fail fast at startup when the encryption key is missing."""
    _fernet()


def encrypt_token(token: str) -> bytes:
    return _fernet().encrypt(token.encode())


def decrypt_token(encrypted: bytes) -> str:
    return _fernet().decrypt(bytes(encrypted)).decode()
