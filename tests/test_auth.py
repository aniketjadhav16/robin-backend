import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

from app.services import profile_service
from tests.conftest import make_token


async def test_me_requires_token(client):
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 401


async def test_me_rejects_garbage_token(client):
    response = await client.get(
        "/api/v1/users/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401


async def test_me_rejects_expired_token(client):
    token = make_token(expired=True)
    response = await client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


async def test_me_returns_user_for_valid_token(client, monkeypatch):
    user_id = uuid.uuid4()
    token = make_token(sub=str(user_id), email="jane@example.com")

    fake_profile = SimpleNamespace(
        id=user_id,
        name=None,
        phone=None,
        currency="INR",
        monthly_income=None,
        onboarding_completed=False,
        created_at=datetime.now(timezone.utc),
    )

    async def fake_get_or_create_profile(db, uid):
        assert uid == user_id
        return fake_profile

    monkeypatch.setattr(profile_service, "get_or_create_profile", fake_get_or_create_profile)

    response = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(user_id)
    assert body["email"] == "jane@example.com"
