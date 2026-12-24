"""Tests for AES-256-GCM encryption, AAD tamper detection, and input validation."""

from __future__ import annotations

import secrets

import pytest
from fastapi import HTTPException

from app.documents.encryption import EncryptionError, decrypt_bytes, encrypt_bytes
from app.security.validation import sanitize_filename, validate_uploaded_file
from app.tests.conftest import make_sample_docx, make_sample_pdf


def test_aes256_gcm_roundtrip_and_unique_nonces():
    key = secrets.token_bytes(32)
    plaintext = b"Sensitive contract clause data."

    c1 = encrypt_bytes(plaintext, associated_data="DOC-1", key=key)
    c2 = encrypt_bytes(plaintext, associated_data="DOC-1", key=key)
    assert c1 != c2  # Random nonce guarantees distinct ciphertext
    assert plaintext not in c1
    assert decrypt_bytes(c1, associated_data="DOC-1", key=key) == plaintext


def test_aes256_gcm_detects_tampering_and_wrong_aad():
    key = secrets.token_bytes(32)
    other_key = secrets.token_bytes(32)
    encrypted = bytearray(encrypt_bytes(b"Contract text", associated_data="DOC-A", key=key))

    with pytest.raises(EncryptionError):
        decrypt_bytes(bytes(encrypted), associated_data="DOC-B", key=key)

    with pytest.raises(EncryptionError):
        decrypt_bytes(bytes(encrypted), associated_data="DOC-A", key=other_key)

    encrypted[-1] ^= 0xFF
    with pytest.raises(EncryptionError):
        decrypt_bytes(bytes(encrypted), associated_data="DOC-A", key=key)


def test_filename_sanitization():
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitize_filename("..\\..\\evil\x00file.docx") == "evilfile.docx"


def test_file_validation_rules():
    valid_pdf = make_sample_pdf()
    v1 = validate_uploaded_file(
        raw_filename="lease.pdf",
        content_type="application/pdf",
        content=valid_pdf,
        max_size_bytes=1024 * 1024,
    )
    assert v1.extension == ".pdf"

    valid_docx = make_sample_docx()
    v2 = validate_uploaded_file(
        raw_filename="nda.docx",
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        content=valid_docx,
        max_size_bytes=1024 * 1024,
    )
    assert v2.extension == ".docx"

    # Spoofed PDF extension with non-PDF bytes
    with pytest.raises(HTTPException) as exc_info:
        validate_uploaded_file(
            raw_filename="fake.pdf",
            content_type="application/pdf",
            content=b"MZ-not-a-pdf",
            max_size_bytes=1024 * 1024,
        )
    assert exc_info.value.status_code == 400

    # Unsupported extension
    with pytest.raises(HTTPException) as exc_info:
        validate_uploaded_file(
            raw_filename="malware.exe",
            content_type="application/octet-stream",
            content=b"binary",
            max_size_bytes=1024 * 1024,
        )
    assert exc_info.value.status_code == 400

    # Oversized file
    with pytest.raises(HTTPException) as exc_info:
        validate_uploaded_file(
            raw_filename="big.pdf",
            content_type="application/pdf",
            content=b"%PDF-" + b"0" * 500,
            max_size_bytes=100,
        )
    assert exc_info.value.status_code == 413
