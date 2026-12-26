"""Tests for registration, duplicate email, Argon2id hashing, JWT, and logout revocation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from app.auth.service import hash_password, verify_password
from app.config import get_settings
from app.database import collections
from app.tests.conftest import register_and_login


def test_argon2id_hashing_and_verification():
    password = "SuperSecretPassword!42"
    hashed = hash_password(password)
    assert hashed.startswith("$argon2id$")
    assert password not in hashed
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_register_login_and_me(test_env):
    client = test_env["client"]
    db = test_env["db"]

    session = register_and_login(
        client,
        name="Priya Sharma",
        email="Priya@Example.COM",
        password="StrongPassword123!",
    )

    stored = db[collections.USERS].find_one({"email": "priya@example.com"})
    assert stored is not None
    assert stored["password_hash"].startswith("$argon2id$")
    assert "StrongPassword123!" not in stored["password_hash"]
    assert "password" not in stored

    me = client.get("/api/auth/me", headers=session["headers"])
    assert me.status_code == 200
    assert me.json()["email"] == "priya@example.com"
    assert me.json()["id"] == session["user"]["id"]


def test_duplicate_email_rejected(test_env):
    client = test_env["client"]
    payload = {
        "name": "User One",
        "email": "dup@example.com",
        "password": "StrongPassword123!",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 201
    dup = client.post("/api/auth/register", json=payload)
    assert dup.status_code == 409


def test_invalid_login_and_unauthorized_access(test_env):
    client = test_env["client"]
    register_and_login(client, email="alice@example.com", password="CorrectPassword1!")

    bad = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword1!"},
    )
    assert bad.status_code == 401

    # Clear HttpOnly cookie set by the login above to verify anonymous access is rejected
    client.cookies.clear()
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_expired_and_tampered_jwt_rejected(test_env):
    client = test_env["client"]
    settings = get_settings()
    now = datetime.now(timezone.utc)

    expired_payload = {
        "sub": "USR-EXPIRED",
        "email": "old@example.com",
        "jti": "expired-jti",
        "type": "access",
        "iat": int((now - timedelta(hours=2)).timestamp()),
        "exp": int((now - timedelta(hours=1)).timestamp()),
    }
    expired_token = jwt.encode(
        expired_payload,
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    resp = client.get("/api/documents", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401

    bad_resp = client.get("/api/documents", headers={"Authorization": "Bearer not.a.jwt"})
    assert bad_resp.status_code == 401


def test_logout_revokes_token(test_env):
    client = test_env["client"]
    session = register_and_login(client, email="logout@example.com")

    assert client.get("/api/auth/me", headers=session["headers"]).status_code == 200
    logout = client.post("/api/auth/logout", headers=session["headers"])
    assert logout.status_code == 200

    # Same token must now be rejected
    after = client.get("/api/auth/me", headers=session["headers"])
    assert after.status_code == 401


def test_register_password_min_8_chars(test_env):
    client = test_env["client"]

    short_resp = client.post(
        "/api/auth/register",
        json={
            "name": "Short Pass",
            "email": "short@example.com",
            "password": "Ab1!xyz",
        },
    )
    assert short_resp.status_code == 400
    assert "at least 8 characters" in short_resp.json()["detail"].lower()

    ok_resp = client.post(
        "/api/auth/register",
        json={
            "name": "Valid Eight",
            "email": "eight@example.com",
            "password": "Ab1!wxyz",
        },
    )
    assert ok_resp.status_code == 201
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "eight@example.com", "password": "Ab1!wxyz"},
    )
    assert login_resp.status_code == 200

