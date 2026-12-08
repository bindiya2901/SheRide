"""Regression: the seeded demo driver must be offered demo ride requests.

The demo driver used to be seeded in Pune while the rider booking flow books in
Bengaluru. ``GET /api/v1/rides/available`` filters requests by distance (default
15 km), so the driver saw "No requests nearby right now." while the admin
console still listed the ride as REQUESTED.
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
from models import Driver, Ride, User
from backend.rides import haversine_distance_km
from security import get_current_user

# MG Road, Bengaluru — the booking flow's default pickup (frontend_web/assets/app.js).
BOOKING_LAT, BOOKING_LON = 12.9756, 77.6068
AVAILABILITY_RADIUS_KM = 15.0  # /available default max_distance_km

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
    SQLModel.metadata.create_all(engine)
    # Seed into the test database instead of the application's real engine.
    monkeypatch.setattr(seed, "engine", engine)
    seed.seed_demo_data()
    yield
    app.dependency_overrides.clear()


def _demo_user(email: str) -> User:
    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == email)).first()
        assert user is not None, f"demo user {email} was not seeded"
        return user


def test_seeded_driver_is_within_the_availability_radius(seeded):
    with Session(engine) as session:
        driver = session.exec(select(Driver)).first()
        assert driver is not None, "no demo driver was seeded"
        distance_km = haversine_distance_km(
            driver.current_latitude,
            driver.current_longitude,
            BOOKING_LAT,
            BOOKING_LON,
        )

    assert distance_km <= AVAILABILITY_RADIUS_KM, (
        f"demo driver is {distance_km:.1f} km from the booking city, "
        f"so no demo ride can pass the {AVAILABILITY_RADIUS_KM:.0f} km filter"
    )


def test_ride_at_booking_default_is_offered_to_the_demo_driver(seeded):
    rider = _demo_user("rider@sheride.app")
    with Session(engine) as session:
        ride = Ride(
            rider_id=rider.id,
            pickup_address="MG Road, Bengaluru",
            destination_address="Indiranagar, Bengaluru",
            pickup_latitude=BOOKING_LAT,
            pickup_longitude=BOOKING_LON,
            destination_latitude=12.9719,
            destination_longitude=77.6412,
            vehicle_type="sedan",
            estimated_distance_km=6.0,
            estimated_duration_mins=18.0,
            estimated_fare=163.0,
            status="REQUESTED",
        )
        session.add(ride)
        session.commit()
        session.refresh(ride)
        ride_id = ride.id

    driver_user = _demo_user("driver@sheride.app")
    app.dependency_overrides[get_current_user] = lambda: driver_user

    response = TestClient(app).get("/api/v1/rides/available")

    assert response.status_code == 200, response.text
    offered = [item["ride_id"] for item in response.json()]
    assert ride_id in offered, (
        f"ride {ride_id} was not offered to the demo driver: {response.json()}"
    )
