"""AES-256-GCM encryption for data at rest (evidence files, TOTP secrets, face embeddings,
camera URLs). The database file as a whole is NOT encrypted."""
import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings


def _key() -> bytes:
    if settings.ENCRYPTION_KEY:
        key = base64.b64decode(settings.ENCRYPTION_KEY)
        if len(key) != 32:
            raise RuntimeError("ENCRYPTION_KEY must be base64 of exactly 32 bytes")
        return key
    # Development fallback only; production startup requires ENCRYPTION_KEY.
    return hashlib.sha256(("enc:" + settings.SECRET_KEY).encode()).digest()


def encrypt_bytes(data: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(_key()).encrypt(nonce, data, None)


def decrypt_bytes(blob: bytes) -> bytes:
    return AESGCM(_key()).decrypt(blob[:12], blob[12:], None)


def encrypt_text(text: str) -> str:
    return base64.b64encode(encrypt_bytes(text.encode())).decode()


def decrypt_text(token: str) -> str:
    return decrypt_bytes(base64.b64decode(token)).decode()
