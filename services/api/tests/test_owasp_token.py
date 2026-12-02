"""Access tokens must match the HealthCore issuer, not only the signature."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from jose import jwt

from tests.helpers import client, login, register

AUDIENCE = "healthcore-company-tools"
SECRET = "test-secret-key-for-unittest"


def test_access_token_with_a_different_issuer_is_rejected() -> None:
    created = register(email="owasp-issuer@healthcore.example")
    assert created.status_code == 201
    user_id = created.json()["id"]
    forged = jwt.encode(
        {
            "sub": str(user_id),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "iss": "https://other.example",
            "aud": AUDIENCE,
            "scope": "incidents:read inventory:read",
        },
        SECRET,
        algorithm="HS256",
    )
    rejected = client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert rejected.status_code == 401

    token = login(email="owasp-issuer@healthcore.example").json()["access_token"]
    accepted = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert accepted.status_code == 200
