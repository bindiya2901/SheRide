"""Admin Settings tab + analytics feeds regression.

The console's Settings tab promises that turning Trip Guardian off actually stops
check-ins, and the analytics cards need stable shapes. These tests use real bearer
tokens (no dependency override) so the admin guard chain is covered too.

* settings and every analytics feed are admin-only;
* Trip Guardian defaults to on and the toggle persists;
* with monitoring off, an off-route sample no longer raises a check-in and no
  guardian event is recorded;
* ride_per_day returns an oldest-first daily series ending today;
* active_drivers and safety_alerts expose the fields the console renders.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

import models  # noqa: F401  (registers every table in SQLModel.metadata)
from backend import seed
from database import get_session
from main import app
from models import TripGuardianEvent
from security import DESIGNATED_ADMIN_EMAIL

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


def _token(client: TestClient, email: str) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": seed.DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _admin(client: TestClient) -> dict:
    return _token(client, DESIGNATED_ADMIN_EMAIL)


def _book_ride(client: TestClient, headers: dict) -> int:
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
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["ride_id"]


def _evaluate(client: TestClient, headers: dict, ride_id: int) -> dict:
    response = client.post(
        "/api/v1/safety/trip-guardian/evaluate",
        json={
            "ride_id": ride_id,
            "route_deviation_km": 2.0,
            "stop_duration_seconds": 600,
            "excess_duration_seconds": 900,
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def _guardian_events(client: TestClient, headers: dict, ride_id: int) -> list:
    response = client.get(
        f"/api/v1/safety/trip-guardian/{ride_id}/history", headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_settings_and_analytics_are_admin_only(seeded):
    client = _client()
    rider = _token(client, "rider@sheride.app")

    assert client.get("/api/v1/admin/settings", headers=rider).status_code == 403
    assert (
        client.patch(
            "/api/v1/admin/settings",
            json={"trip_guardian_enabled": False},
            headers=rider,
        ).status_code
        == 403
    )
    assert client.get("/api/v1/admin/ride_per_day", headers=rider).status_code == 403
    assert client.get("/api/v1/admin/active_drivers", headers=rider).status_code == 403
    assert client.get("/api/v1/admin/safety_alerts", headers=rider).status_code == 403


def test_guardian_defaults_on_and_the_toggle_persists(seeded):
    client = _client()
    admin = _admin(client)

    initial = client.get("/api/v1/admin/settings", headers=admin)
    assert initial.status_code == 200, initial.text
    body = initial.json()
    assert body["trip_guardian_enabled"] is True
    assert body["guardian_thresholds"]["checkin"] == 0.40
    assert body["guardian_thresholds"]["critical"] == 0.70

    off = client.patch(
        "/api/v1/admin/settings",
        json={"trip_guardian_enabled": False},
        headers=admin,
    )
    assert off.status_code == 200, off.text
    assert off.json()["trip_guardian_enabled"] is False
    assert client.get("/api/v1/admin/settings", headers=admin).json()[
        "trip_guardian_enabled"
    ] is False

    on = client.patch(
        "/api/v1/admin/settings",
        json={"trip_guardian_enabled": True},
        headers=admin,
    )
    assert on.status_code == 200, on.text
    assert on.json()["trip_guardian_enabled"] is True


def test_disabling_guardian_stops_checkins_and_new_events(seeded):
    client = _client()
    admin = _admin(client)
    rider = _token(client, "rider@sheride.app")
    ride_id = _book_ride(client, rider)

    live = _evaluate(client, rider, ride_id)
    assert live["checkin_required"] is True, live
    assert live["event_type"] == "CRITICAL_ANOMALY", live
    assert live["guardian_enabled"] is True
    assert len(_guardian_events(client, rider, ride_id)) == 1

    paused = client.patch(
        "/api/v1/admin/settings",
        json={"trip_guardian_enabled": False},
        headers=admin,
    )
    assert paused.status_code == 200, paused.text

    muted = _evaluate(client, rider, ride_id)
    assert muted["checkin_required"] is False, muted
    assert muted["guardian_enabled"] is False, muted
    assert muted["event_type"] == "GUARDIAN_DISABLED", muted
    # The score is still reported, so the console can show what would have fired.
    assert muted["monitoring_score"] >= 0.70
    # Nothing new was written while monitoring was off.
    assert len(_guardian_events(client, rider, ride_id)) == 1
    with Session(engine) as session:
        stored = session.exec(select(TripGuardianEvent)).all()
        assert len(stored) == 1

    client.patch(
        "/api/v1/admin/settings",
        json={"trip_guardian_enabled": True},
        headers=admin,
    )
    again = _evaluate(client, rider, ride_id)
    assert again["checkin_required"] is True, again
    assert len(_guardian_events(client, rider, ride_id)) == 2


def test_ride_per_day_is_an_oldest_first_daily_series(seeded):
    client = _client()
    admin = _admin(client)
    rider = _token(client, "rider@sheride.app")
    _book_ride(client, rider)

    response = client.get("/api/v1/admin/ride_per_day?days=7", headers=admin)
    assert response.status_code == 200, response.text
    series = response.json()
    assert isinstance(series, list) and len(series) == 7, series

    dates = [bucket["date"] for bucket in series]
    assert dates == sorted(dates), dates
    assert dates[-1] == __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc
    ).strftime("%Y-%m-%d")

    for bucket in series:
        assert set(bucket) >= {"date", "rides", "completed", "cancelled"}

    # The ride booked above landed in today's bucket.
    assert series[-1]["rides"] >= 1, series[-1]
    assert sum(bucket["rides"] for bucket in series) >= 1


def test_active_drivers_and_safety_alerts_expose_console_fields(seeded):
    client = _client()
    admin = _admin(client)
    rider = _token(client, "rider@sheride.app")

    drivers = client.get("/api/v1/admin/active_drivers", headers=admin)
    assert drivers.status_code == 200, drivers.text
    rows = drivers.json()
    assert isinstance(rows, list) and rows, "the seeded online driver should appear"
    row = rows[0]
    for field in ("driver_id", "full_name", "vehicle_type", "vehicle_number",
                  "rating_average", "total_rides", "is_online"):
        assert field in row, f"{field} missing from active_drivers row: {row}"
    assert row["is_online"] is True

    sos = client.post(
        "/api/v1/safety/sos",
        json={"latitude": 12.9756, "longitude": 77.6068, "message": "Test SOS"},
        headers=rider,
    )
    assert sos.status_code in (200, 201), sos.text

    alerts = client.get("/api/v1/admin/safety_alerts", headers=admin)
    assert alerts.status_code == 200, alerts.text
    feed = alerts.json()
    assert isinstance(feed, list) and feed, "the SOS just raised should be listed"
    assert any(item["kind"] == "SOS" for item in feed), feed
    for item in feed:
        assert set(item) >= {"kind", "status", "created_at"}
