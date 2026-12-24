"""AES-256-GCM encryption and decryption utilities for stored contract data."""

from __future__ import annotations

import hashlib
import os
from typing import Optional

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings

ENVELOPE_VERSION = b"\x01"
NONCE_SIZE_BYTES = 12


class EncryptionError(RuntimeError):
    """Raised when encryption or decryption fails (e.g., wrong key or tampered data)."""


def compute_sha256(data: bytes) -> str:
    """Return hex SHA-256 digest of bytes for integrity tracking."""
    return hashlib.sha256(data).hexdigest()


def _get_cipher(key: Optional[bytes] = None) -> AESGCM:
    resolved_key = key if key is not None else get_settings().decode_encryption_key()
    if len(resolved_key) != 32:
        raise EncryptionError("AES-256-GCM requires a 32-byte encryption key.")
    return AESGCM(resolved_key)


def encrypt_bytes(
    plaintext: bytes,
    *,
    associated_data: Optional[str] = None,
    key: Optional[bytes] = None,
) -> bytes:
    """Encrypt bytes using AES-256-GCM.

    Output envelope:
        [1-byte version (0x01)] || [12-byte random nonce] || [ciphertext + 16-byte GCM tag]
    """
    cipher = _get_cipher(key)
    nonce = os.urandom(NONCE_SIZE_BYTES)
    aad = associated_data.encode("utf-8") if associated_data else None
    ciphertext = cipher.encrypt(nonce, plaintext, aad)
    return ENVELOPE_VERSION + nonce + ciphertext


def decrypt_bytes(
    payload: bytes,
    *,
    associated_data: Optional[str] = None,
    key: Optional[bytes] = None,
) -> bytes:
    """Decrypt an AES-256-GCM envelope produced by `encrypt_bytes`."""
    min_len = 1 + NONCE_SIZE_BYTES + 16
    if len(payload) < min_len:
        raise EncryptionError("Encrypted payload is truncated or malformed.")
    if payload[:1] != ENVELOPE_VERSION:
        raise EncryptionError("Unsupported encryption envelope version.")

    nonce = payload[1 : 1 + NONCE_SIZE_BYTES]
    ciphertext = payload[1 + NONCE_SIZE_BYTES :]
    aad = associated_data.encode("utf-8") if associated_data else None

    cipher = _get_cipher(key)
    try:
        return cipher.decrypt(nonce, ciphertext, aad)
    except InvalidTag as exc:
        raise EncryptionError(
            "Decryption failed: authentication tag mismatch or wrong key."
        ) from exc


def encrypt_text(
    text: str,
    *,
    associated_data: Optional[str] = None,
    key: Optional[bytes] = None,
) -> bytes:
    """Encrypt a UTF-8 string using AES-256-GCM."""
    return encrypt_bytes(text.encode("utf-8"), associated_data=associated_data, key=key)


def decrypt_text(
    payload: bytes,
    *,
    associated_data: Optional[str] = None,
    key: Optional[bytes] = None,
) -> str:
    """Decrypt an AES-256-GCM envelope back to a UTF-8 string."""
    return decrypt_bytes(payload, associated_data=associated_data, key=key).decode("utf-8")
