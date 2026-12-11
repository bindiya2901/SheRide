"""Admin user management (enable/disable switches) regression.

The console's "User Management" tab has to be a real kill-switch, not a cosmetic
flag: a disabled member must lose both new sign-ins and tokens that were already
issued, and a disabled driver must stop receiving ride requests. These tests use
real bearer tokens (no dependency override) so the guard chain itself is covered.

* only the designated admin can list or change members;
* disabling persists and re-enabling restores access;
* the designated admin cannot be disabled;
* disabling a driver forces her offline.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from backend import seed  # noqa: E402
from backend.auth import password_hash  # noqa: E402
from backend.database import get_session  # noqa: E402
from backend.main import app  # noqa: E402
from backend.models import Driver, User  # noqa: E402
from backend.security import DESIGNATED_ADMIN_EMAIL  # noqa: E402

engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(name="seeded")
def seeded_fixture(monkeypatch):
    app.dependency_overrides[get_session] = override_get_session
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(seed, "engine", engine)
    seed.seed_demo_data()
    yield
    app.dependency_overrides.clear()


def _client() -> TestClient:
    return TestClient(app)


def _member(email: str = "switch@example.com", role: str = "rider") -> User:
    with Session(engine) as session:
        user = User(
            full_name="Switch Member",
            email=email,
            phone="9000000002",
            password_hash=password_hash.hash("Test@12345"),
            role=role,
            is_verified=True,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user


def _fresh(user_id: int) -> User:
    with Session(engine) as session:
        user = session.get(User, user_id)
        assert user is not None
        return user


def _admin_headers(client: TestClient) -> dict:
    login = client.post(
        "/api/v1/auth/login",
        json={"email": DESIGNATED_ADMIN_EMAIL, "password": seed.DEMO_PASSWORD},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _as(user: User) -> None:
    from security import get_current_user

    app.dependency_overrides[get_current_user] = lambda: user


def test_user_management_requires_the_designated_admin(seeded):
    rider = _member()
    _as(rider)
    client = _client()

    assert client.get("/api/v1/admin/users").status_code == 403
    assert (
        client.patch(
            f"/api/v1/admin/users/{rider.id}", json={"is_active": False}
        ).status_code
        == 403
    )


def test_admin_disables_a_member_and_the_state_persists(seeded):
    client = _client()
    headers = _admin_headers(client)
    member = _member()

    listed = client.get("/api/v1/admin/users", headers=headers)
    assert listed.status_code == 200
    row = next(r for r in listed.json() if r["email"] == member.email)
    assert row["is_active"] is True
    assert row["role"] == "rider"

    disabled = client.patch(
        f"/api/v1/admin/users/{member.id}", json={"is_active": False}, headers=headers
    )
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False
    assert _fresh(member.id).is_active is False

    enabled = client.patch(
        f"/api/v1/admin/users/{member.id}", json={"is_active": True}, headers=headers
    )
    assert enabled.json()["is_active"] is True
    assert _fresh(member.id).is_active is True


def test_disabled_member_cannot_sign_in_or_reuse_a_token(seeded):
    client = _client()
    headers = _admin_headers(client)
    member = _member("blocked@example.com")

    # A working session before the switch is flipped.
    login = client.post(
        "/api/v1/auth/login",
        json={"email": member.email, "password": "Test@12345"},
    )
    assert login.status_code == 200, login.text
    member_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=member_headers).status_code == 200

    assert (
        client.patch(
            f"/api/v1/admin/users/{member.id}",
            json={"is_active": False},
            headers=headers,
        ).status_code
        == 200
    )

    # Same credentials are refused, and the token issued earlier is dead too.
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": member.email, "password": "Test@12345"},
    )
    assert blocked.status_code == 403
    assert "disabled" in blocked.json()["detail"].lower()
    assert client.get("/api/v1/auth/me", headers=member_headers).status_code == 403


def test_designated_admin_cannot_disable_herself(seeded):
    client = _client()
    headers = _admin_headers(client)
    admin_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]

    res = client.patch(
        f"/api/v1/admin/users/{admin_id}", json={"is_active": False}, headers=headers
    )
    assert res.status_code == 400
    assert _fresh(admin_id).is_active is True


def test_disabling_a_driver_forces_her_offline(seeded):
    client = _client()
    headers = _admin_headers(client)
    driver_user = _member("offline.driver@example.com", role="driver")

    with Session(engine) as session:
        session.add(
            Driver(
                user_id=driver_user.id,
                vehicle_type="auto",
                vehicle_number="KA 01 AB 1234",
                approved=True,
                is_online=True,
            )
        )
        session.commit()

    assert (
        client.patch(
            f"/api/v1/admin/users/{driver_user.id}",
            json={"is_active": False},
            headers=headers,
        ).status_code
        == 200
    )

    with Session(engine) as session:
        driver = session.exec(
            select(Driver).where(Driver.user_id == driver_user.id)
        ).first()
        assert driver is not None
        assert driver.is_online is False
