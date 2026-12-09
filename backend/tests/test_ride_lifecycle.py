"""Lifecycle regression: accept -> arrive -> OTP -> in progress -> completed.

The demo-geo bug showed how a silent state mismatch can break the ride flow while
every screen still renders. This pins the post-accept half of the loop, which the
browser checks never reached:

* the driver must not see the rider's plaintext PIN,
* the PIN must be rejected when wrong or expired,
* only the assigned driver may start or finish the trip,
* completing the ride must pay the driver (``total_rides`` / ``final_fare``).
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, select

import models  # noqa: F401  (registers every table in SQLModel.metadata)
from backend import seed
from database import get_session
from main import app
from models import Driver, RideOTP, User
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
    # The in-memory engine is shared by the module, so tables and rows would
    # otherwise leak between tests (an accepted ride from one test showed up as
    # another driver's "active trip"). Reset to the same seed for every test.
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
    """Act as ``user`` for the next request."""
    app.dependency_overrides[get_current_user] = lambda: user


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


def _accepted_ride(client: TestClient, rider: User, driver_user: User):
    """Book a ride, have the demo driver accept it, and read the rider's PIN."""
    ride_id = _book_ride(client, rider)

    _as(driver_user)
    accept = client.post(f"/api/v1/rides/{ride_id}/accept")
    assert accept.status_code == 200, accept.text
    assert accept.json()["status"] == "DRIVER_ASSIGNED"

    _as(rider)
    detail = client.get(f"/api/v1/rides/{ride_id}")
    assert detail.status_code == 200, detail.text
    otp_code = detail.json()["otp_code"]
    assert otp_code and len(str(otp_code)) == 4, f"rider saw no 4-digit PIN: {otp_code}"
    return ride_id, str(otp_code)


def _expire_otp(ride_id: int) -> None:
    with Session(engine) as session:
        record = session.exec(
            select(RideOTP).where(RideOTP.ride_id == ride_id)
        ).first()
        assert record is not None
        record.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        session.add(record)
        session.commit()


def test_full_ride_lifecycle_completes_and_credits_the_driver(seeded):
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)

    with Session(engine) as session:
        driver = session.exec(select(Driver)).first()
        rides_before = driver.total_rides
        driver_id = driver.id

    ride_id, otp_code = _accepted_ride(client, rider, driver_user)

    # The driver must never see the rider's plaintext PIN.
    _as(driver_user)
    driver_view = client.get(f"/api/v1/rides/{ride_id}")
    assert driver_view.status_code == 200, driver_view.text
    assert driver_view.json()["otp_code"] is None, (
        "assigned driver received the rider's plaintext OTP"
    )

    arrived = client.post(f"/api/v1/rides/{ride_id}/arrived")
    assert arrived.status_code == 200, arrived.text
    assert arrived.json()["status"] == "DRIVER_ARRIVED"

    wrong = "0000" if otp_code != "0000" else "1111"
    rejected = client.post(f"/api/v1/rides/{ride_id}/verify-otp", json={"otp_code": wrong})
    assert rejected.status_code == 400, rejected.text

    verified = client.post(f"/api/v1/rides/{ride_id}/verify-otp", json={"otp_code": otp_code})
    assert verified.status_code == 200, verified.text
    assert verified.json()["status"] == "IN_PROGRESS"

    completed = client.post(f"/api/v1/rides/{ride_id}/complete")
    assert completed.status_code == 200, completed.text
    payload = completed.json()
    assert payload["status"] == "COMPLETED"
    assert payload["final_fare"] and payload["final_fare"] > 0

    with Session(engine) as session:
        driver = session.get(Driver, driver_id)
        assert driver.total_rides == rides_before + 1, (
            f"completed ride did not credit the driver: {rides_before} -> {driver.total_rides}"
        )


def test_rider_cannot_start_the_trip_with_the_pin(seeded):
    """Only the assigned driver may verify the PIN."""
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)

    ride_id, otp_code = _accepted_ride(client, rider, driver_user)

    _as(rider)
    response = client.post(f"/api/v1/rides/{ride_id}/verify-otp", json={"otp_code": otp_code})
    assert response.status_code == 403, (
        f"rider could start the trip without the driver: {response.status_code} {response.text}"
    )

    with Session(engine) as session:
        record = session.exec(select(RideOTP).where(RideOTP.ride_id == ride_id)).first()
        assert record.verified is False, "rider's request marked the PIN as verified"


def test_rider_cannot_complete_an_in_progress_ride(seeded):
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)

    ride_id, otp_code = _accepted_ride(client, rider, driver_user)

    _as(driver_user)
    assert client.post(f"/api/v1/rides/{ride_id}/arrived").status_code == 200
    assert (
        client.post(f"/api/v1/rides/{ride_id}/verify-otp", json={"otp_code": otp_code}).status_code
        == 200
    )

    _as(rider)
    response = client.post(f"/api/v1/rides/{ride_id}/complete")
    assert response.status_code == 403, (
        f"rider could close a trip in the driver's name: {response.status_code} {response.text}"
    )


def test_expired_pin_is_rejected(seeded):
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)

    ride_id, otp_code = _accepted_ride(client, rider, driver_user)
    _expire_otp(ride_id)

    _as(driver_user)
    response = client.post(f"/api/v1/rides/{ride_id}/verify-otp", json={"otp_code": otp_code})
    assert response.status_code == 400, (
        f"an expired PIN was accepted: {response.status_code} {response.text}"
    )
    assert "expired" in response.text.lower()


def test_active_ride_endpoint_returns_the_running_trip_to_both_sides(seeded):
    """The client resumes a trip after a reload, so both roles must find it.

    The rider's PIN comes back on this endpoint (it is the same ride they can
    already open), but the driver must still never receive it in plaintext.
    """
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)

    ride_id = _book_ride(client, rider)

    _as(rider)
    rider_view = client.get("/api/v1/rides/active")
    assert rider_view.status_code == 200, rider_view.text
    rider_body = rider_view.json()
    assert rider_body["id"] == ride_id
    assert rider_body["status"] == "REQUESTED"
    assert rider_body["otp_code"] is None, "no PIN exists before a driver accepts"

    _as(driver_user)
    assert client.get("/api/v1/rides/active").status_code == 404, (
        "an unassigned driver has no active trip to resume"
    )

    accept = client.post(f"/api/v1/rides/{ride_id}/accept")
    assert accept.status_code == 200, accept.text

    driver_view = client.get("/api/v1/rides/active")
    assert driver_view.status_code == 200, driver_view.text
    driver_body = driver_view.json()
    assert driver_body["id"] == ride_id
    assert driver_body["status"] == "DRIVER_ASSIGNED"
    assert driver_body["otp_code"] is None, "the driver must not see the rider's PIN"

    _as(rider)
    rider_after = client.get("/api/v1/rides/active").json()
    assert rider_after["id"] == ride_id
    assert rider_after["otp_code"] and len(str(rider_after["otp_code"])) == 4


def test_active_ride_is_scoped_to_the_caller(seeded):
    """A resume lookup must never hand someone else's trip to another account."""
    rider = _user("rider@sheride.app")
    admin = _user("admin@sheride.app")
    client = TestClient(app)

    ride_id = _book_ride(client, rider)
    _as(rider)
    assert client.get("/api/v1/rides/active").json()["id"] == ride_id

    # The admin console has no personal trip, so it must not adopt the rider's.
    _as(admin)
    assert client.get("/api/v1/rides/active").status_code == 404
