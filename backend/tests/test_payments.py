import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel

from main import app  # Assuming the FastAPI app is defined in main.py
from database import get_session
import models  # noqa: F401  (registers every table in SQLModel.metadata)
from models import Ride, User, Payment

# Use an in-memory SQLite database for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)

# Override the dependency to use the test DB session
def override_get_session():
    with Session(engine) as session:
        yield session

client = TestClient(app)

@pytest.fixture(name="setup_db")
def setup_db_fixture():
    # Bind this module's engine per test: every test module owns its own engine,
    # so a module-level override would be clobbered by whichever module imported last.
    app.dependency_overrides[get_session] = override_get_session
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        # Create a test user
        user = User(
            id=1,
            full_name="Test User",
            email="test@example.com",
            phone="+911234567890",
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        # Create a test ride linked to the user
        ride = Ride(
            id=1,
            rider_id=user.id,
            driver_id=None,
            estimated_fare=150.0,
            estimated_distance_km=12.5,
            status="BOOKED",
        )
        session.add(ride)
        session.commit()
        session.refresh(ride)
    yield
    # Teardown
    SQLModel.metadata.drop_all(engine)
    app.dependency_overrides.pop(get_session, None)
    app.dependency_overrides.pop(get_current_user, None)

from security import get_current_user

def test_create_order_success(setup_db, monkeypatch):
    # Mock authentication dependency to return the test user
    def mock_get_current_user():
        return User(id=1, full_name="Test User", email="test@example.com", phone="+911234567890", role="rider", is_verified=True)
    monkeypatch.setattr("security.get_current_user", mock_get_current_user)
    app.dependency_overrides[get_current_user] = mock_get_current_user

    response = client.post(
        "/api/v1/payments/create-order",
        json={"ride_id": 1},
    )
    assert response.status_code == 200
    data = response.json()
    assert "order_id" in data
    assert data["ride_id"] == 1
    assert data["amount"] == 150.0
    assert data["currency"] == "INR"
    assert data["key_id"].startswith("rzp_test_")

def test_verify_payment_success(setup_db, monkeypatch):
    def mock_get_current_user():
        return User(id=1, full_name="Test User", email="test@example.com", phone="+911234567890", role="rider", is_verified=True)
    monkeypatch.setattr("security.get_current_user", mock_get_current_user)
    app.dependency_overrides[get_current_user] = mock_get_current_user

    # First create an order (simplified, using the same endpoint)
    order_resp = client.post(
        "/api/v1/payments/create-order",
        json={"ride_id": 1},
    )
    order_id = order_resp.json()["order_id"]

    verify_payload = {
        "order_id": order_id,
        "ride_id": 1,
        "transaction_ref": "txn_test_12345",
        "client_signature": "dummy_signature",
    }
    resp = client.post("/api/v1/payments/verify", json=verify_payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    assert data["transaction_ref"] == "txn_test_12345"

def test_duplicate_payment_prevention(setup_db, monkeypatch):
    def mock_get_current_user():
        return User(id=1, full_name="Test User", email="test@example.com", phone="+911234567890", role="rider", is_verified=True)
    monkeypatch.setattr("security.get_current_user", mock_get_current_user)
    app.dependency_overrides[get_current_user] = mock_get_current_user

    # Create and verify once
    order_resp = client.post("/api/v1/payments/create-order", json={"ride_id": 1})
    order_id = order_resp.json()["order_id"]
    payload = {
        "order_id": order_id,
        "ride_id": 1,
        "transaction_ref": "txn_duplicate",
        "client_signature": "sig",
    }
    client.post("/api/v1/payments/verify", json=payload)
    # Attempt duplicate verification
    dup_resp = client.post("/api/v1/payments/verify", json=payload)
    assert dup_resp.status_code == 200
    dup_data = dup_resp.json()
    assert dup_data["message"] == "Payment was already completed."
    assert dup_data["transaction_ref"] == "txn_duplicate"
