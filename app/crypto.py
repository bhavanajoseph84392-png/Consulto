"""Symmetric encryption for stored integration tokens."""
import base64
import hashlib
import os

from cryptography.fernet import Fernet


def _fernet(secret_override: str | None = None) -> Fernet:
    secret = (secret_override if secret_override is not None else os.environ.get("TOKEN_ENCRYPTION_KEY", "")).strip()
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


def rotate_token(encrypted: bytes, old_secret: str, new_secret: str) -> bytes:
    """A4: Re-encrypt a stored token from old_secret to new_secret without data loss."""
    plaintext = _fernet(old_secret).decrypt(bytes(encrypted)).decode()
    return _fernet(new_secret).encrypt(plaintext.encode())


def rotate_all_integrations(conn, old_secret: str, new_secret: str) -> int:
    """A4: Re-encrypt every row in public.integrations in one transaction; roll back on any failure."""
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, encrypted_token FROM public.integrations")
            rows = cur.fetchall()
            for row in rows:
                row_id = row["id"] if isinstance(row, dict) else row[0]
                enc = row["encrypted_token"] if isinstance(row, dict) else row[1]
                new_enc = rotate_token(enc, old_secret, new_secret)
                cur.execute(
                    "UPDATE public.integrations SET encrypted_token = %s WHERE id = %s",
                    (new_enc, row_id),
                )
        conn.commit()
        return len(rows)
    except Exception:
        conn.rollback()
        raise
