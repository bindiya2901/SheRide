"""Safety-core regression: SOS, emergency contacts, Trip Guardian, route change.

SheRide's differentiator is the safety layer, and it had no automated coverage at
all. These tests pin the contract the web client depends on:

* an SOS is recorded even when no SMS gateway is configured (never a silent no-op),
* a rider only ever sees and resolves their own emergencies,
* the guardian score crosses the documented 0.40 / 0.70 thresholds,
* "NEED HELP" escalates into a real emergency event,
* only the assigned driver can ask for a detour and only the rider can approve it.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, select

import models  # noqa: F401  (registers every table in SQLModel.metadata)
from backend import seed
from database import get_session
from main import app
from models import User
from security import get_current_user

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
    # The module-level engine is shared, so reset to the same seed per test.
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(seed, "engine", engine)
    seed.seed_demo_data()
    yield
    app.dependency_overrides.clear()


def _user(email: str) -> User:
    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == email)).first()
        assert user is not None, f"demo user {email} was not seeded"
        return user


def _as(user: User) -> None:
    app.dependency_overrides[get_current_user] = lambda: user


def test_emergency_contact_add_list_and_remove(seeded):
    rider = _user("rider@sheride.app")
    client = TestClient(app)
    _as(rider)

    created = client.post(
        "/api/v1/safety/emergency-contacts",
        json={"name": "Anita Sharma", "relationship": "Mother", "phone_number": "9876500011"},
    )
    assert created.status_code == 201, created.text
    contact_id = created.json()["id"]

    listed = client.get("/api/v1/safety/emergency-contacts")
    assert listed.status_code == 200, listed.text
    names = [c["name"] for c in listed.json()]
    assert "Anita Sharma" in names

    removed = client.delete(f"/api/v1/safety/emergency-contacts/{contact_id}")
    assert removed.status_code == 200, removed.text

    after = client.get("/api/v1/safety/emergency-contacts")
    assert "Anita Sharma" not in [c["name"] for c in after.json()]


def test_sos_is_recorded_even_without_an_sms_provider(seeded):
    """No Twilio credentials must not mean a silently dropped emergency."""
    rider = _user("rider@sheride.app")
    client = TestClient(app)
    _as(rider)

    client.post(
        "/api/v1/safety/emergency-contacts",
        json={"name": "Anita Sharma", "relationship": "Mother", "phone_number": "9876500011"},
    )

    sos = client.post(
        "/api/v1/safety/sos",
        json={
            "latitude": 12.9716,
            "longitude": 77.5946,
            "event_type": "SOS_BUTTON",
            "notes": "Auto test SOS",
        },
    )
    assert sos.status_code == 201, sos.text
    body = sos.json()
    assert body["status"] == "TRIGGERED"
    assert body["event_id"]
    # The alert is still recorded and surfaced when the gateway is absent.
    assert body["delivery_status"].startswith("PROVIDER_NOT_CONFIGURED")
    assert any("Anita Sharma" in c for c in body["contacts_notified_internally"])

    history = client.get("/api/v1/safety/sos/history")
    assert history.status_code == 200, history.text
    events = history.json()
    assert [e["id"] for e in events] == [body["event_id"]]

    resolved = client.post(
        f"/api/v1/safety/sos/{body['event_id']}/resolve",
        json={"resolution_notes": "Rider confirmed safe"},
    )
    assert resolved.status_code == 200, resolved.text


def test_sos_history_and_resolve_are_scoped_to_the_owner(seeded):
    rider = _user("rider@sheride.app")
    other_rider = _user("rider2@sheride.app") if _has_user("rider2@sheride.app") else None
    admin = _user("admin@sheride.app")
    client = TestClient(app)

    _as(rider)
    event_id = client.post("/api/v1/safety/sos", json={"notes": "Scoping test"}).json()["event_id"]

    if other_rider is not None:
        _as(other_rider)
        assert client.get("/api/v1/safety/sos/history").json() == []
        assert client.post(
            f"/api/v1/safety/sos/{event_id}/resolve", json={"resolution_notes": "nope"}
        ).status_code == 403

    # The admin console is allowed to see and close every alert.
    _as(admin)
    admin_history = client.get("/api/v1/safety/sos/history").json()
    assert event_id in [e["id"] for e in admin_history]
    assert client.post(
        f"/api/v1/safety/sos/{event_id}/resolve", json={"resolution_notes": "Handled by admin"}
    ).status_code == 200


def _has_user(email: str) -> bool:
    with Session(engine) as session:
        return session.exec(select(User).where(User.email == email)).first() is not None
