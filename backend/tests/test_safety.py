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
    contact_id = created.json()["contact"]["id"]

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


def _book_ride(client: TestClient, rider: User) -> int:
    _as(rider)
    response = client.post(
        "/api/v1/rides/",
        json={
            "pickup_address": "MG Road, Bengaluru",
            "destination_address": "Indiranagar, Bengaluru",
            "pickup_latitude": 12.9756,
            "pickup_longitude": 77.6068,
            "destination_latitude": 12.9719,
            "destination_longitude": 77.6412,
            "vehicle_type": "sedan",
            "selected_route_preference": "safe_short",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["ride_id"]


def _guardian_events(client: TestClient, ride_id: int) -> list:
    _as(_user("rider@sheride.app"))
    response = client.get(f"/api/v1/safety/trip-guardian/{ride_id}/history")
    assert response.status_code == 200, response.text
    return response.json()


def test_guardian_score_crosses_the_documented_thresholds(seeded):
    """R = 0.5*Dn + 0.3*Sn + 0.2*Tn with check-ins at 0.40 and criticals at 0.70."""
    rider = _user("rider@sheride.app")
    client = TestClient(app)
    ride_id = _book_ride(client, rider)

    quiet = client.post(
        "/api/v1/safety/trip-guardian/evaluate",
        json={"ride_id": ride_id, "route_deviation_km": 0.1, "stop_duration_seconds": 30,
              "excess_duration_seconds": 20},
    )
    assert quiet.status_code == 200, quiet.text
    quiet_body = quiet.json()
    assert quiet_body["monitoring_score"] < 0.40
    assert quiet_body["checkin_required"] is False
    assert quiet_body["event_type"] == "NORMAL_MONITORING"

    # 1.0 km off route plus a 6 minute stop and 6 excess minutes: 0.25+0.30+0.13.
    warn = client.post(
        "/api/v1/safety/trip-guardian/evaluate",
        json={"ride_id": ride_id, "route_deviation_km": 1.0, "stop_duration_seconds": 360,
              "excess_duration_seconds": 360},
    )
    assert warn.status_code == 200, warn.text
    warn_body = warn.json()
    assert 0.40 <= warn_body["monitoring_score"] < 0.70, warn_body
    assert warn_body["checkin_required"] is True
    assert warn_body["event_type"] == "CHECKIN_REQUIRED"

    critical = client.post(
        "/api/v1/safety/trip-guardian/evaluate",
        json={"ride_id": ride_id, "route_deviation_km": 2.0, "stop_duration_seconds": 600,
              "excess_duration_seconds": 900},
    )
    assert critical.status_code == 200, critical.text
    assert critical.json()["monitoring_score"] >= 0.70
    assert critical.json()["event_type"] == "CRITICAL_ANOMALY"

    assert len(_guardian_events(client, ride_id)) == 3


def test_guardian_need_help_escalates_to_an_emergency_event(seeded):
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)
    ride_id = _book_ride(client, rider)

    client.post(
        "/api/v1/safety/trip-guardian/evaluate",
        json={"ride_id": ride_id, "route_deviation_km": 2.0, "stop_duration_seconds": 600,
              "excess_duration_seconds": 900},
    )
    event_id = _guardian_events(client, ride_id)[0]["id"]

    # The driver must not answer the rider's own safety check-in.
    _as(driver_user)
    assert client.post(
        f"/api/v1/safety/trip-guardian/{event_id}/respond", json={"response": "IM_SAFE"}
    ).status_code == 403

    _as(rider)
    assert client.post(
        f"/api/v1/safety/trip-guardian/{event_id}/respond", json={"response": "MAYBE"}
    ).status_code == 400

    help_ = client.post(
        f"/api/v1/safety/trip-guardian/{event_id}/respond", json={"response": "NEED_HELP"}
    )
    assert help_.status_code == 200, help_.text
    assert help_.json()["user_response"] == "NEED_HELP"

    # "Need help" must create a real emergency event, not just a flag.
    history = client.get("/api/v1/safety/sos/history").json()
    escalated = [e for e in history if e["event_type"] == "TRIP_GUARDIAN_ESCALATION"]
    assert escalated, f"no escalation recorded: {history}"
    assert escalated[0]["status"] == "TRIGGERED"


def test_live_trip_deviation_reaches_the_rider_as_a_checkin(seeded):
    """A driver going off-route during a trip must produce a rider check-in.

    Before this hook the deviation was only logged/broadcast, so the "continuous
    monitoring" promise never surfaced anywhere the rider could answer it.
    """
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)

    ride_id = _book_ride(client, rider)
    _as(driver_user)
    assert client.post(f"/api/v1/rides/{ride_id}/accept").status_code == 200
    assert client.post(f"/api/v1/rides/{ride_id}/arrived").status_code == 200

    _as(rider)
    otp_code = client.get(f"/api/v1/rides/{ride_id}").json()["otp_code"]
    _as(driver_user)
    started = client.post(f"/api/v1/rides/{ride_id}/verify-otp", json={"otp_code": str(otp_code)})
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "IN_PROGRESS"

    # Far off the pickup -> destination line: roughly 13 km of extra distance.
    off_route = client.post(
        f"/api/v1/rides/{ride_id}/location",
        json={"latitude": 12.88, "longitude": 77.50, "speed": 22.0},
    )
    assert off_route.status_code == 200, off_route.text

    events = _guardian_events(client, ride_id)
    pending = [e for e in events if e["user_response"] == "PENDING"]
    assert pending, f"off-route trip produced no rider check-in: {events}"
    assert pending[0]["event_type"] in ("CHECKIN_REQUIRED", "CRITICAL_ANOMALY")
    assert pending[0]["monitoring_score"] >= 0.40

    # The rider answers it, and the alert stops being pending.
    answered = client.post(
        f"/api/v1/safety/trip-guardian/{pending[0]['id']}/respond", json={"response": "IM_SAFE"}
    )
    assert answered.status_code == 200, answered.text
    assert [e["user_response"] for e in _guardian_events(client, ride_id) if e["id"] == pending[0]["id"]] == [
        "IM_SAFE"
    ]


def test_route_change_needs_the_assigned_driver_and_rider_approval(seeded):
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)

    ride_id = _book_ride(client, rider)

    # Nobody is assigned yet, so no detour can be requested.
    _as(driver_user)
    assert client.post(
        f"/api/v1/rides/{ride_id}/request-route-change",
        json={"reason": "Traffic", "new_route_polyline": "abc", "estimated_extra_km": 1.2},
    ).status_code == 403

    accept = client.post(f"/api/v1/rides/{ride_id}/accept")
    assert accept.status_code == 200, accept.text

    requested = client.post(
        f"/api/v1/rides/{ride_id}/request-route-change",
        json={"reason": "Road closed", "new_route_polyline": "abc", "estimated_extra_km": 1.2},
    )
    assert requested.status_code == 200, requested.text
    assert requested.json()["status"] == "PENDING_RIDER_APPROVAL"

    # Only the rider decides.
    assert client.post(
        f"/api/v1/rides/{ride_id}/approve-route-change",
        json={"approved": True, "notes": "driver attempt"},
    ).status_code == 403

    _as(rider)
    approved = client.post(
        f"/api/v1/rides/{ride_id}/approve-route-change",
        json={"approved": True, "notes": "Fine, please take the detour"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["approved"] is True

    detail = client.get(f"/api/v1/rides/{ride_id}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["route_change_approved_by_rider"] is True
