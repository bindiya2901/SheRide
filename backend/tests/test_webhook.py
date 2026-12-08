import pytest
from fastapi.testclient import TestClient
from main import app
from database import get_session
from sqlmodel import Session, SQLModel, create_engine
from sqlalchemy.pool import StaticPool
from models import Payment, Ride, User
import hmac, hashlib, json

# In‑memory test DB
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)

# Override dependency
def override_get_session():
    with Session(engine) as session:
        yield session

client = TestClient(app)

@pytest.fixture(name="setup_db")
def setup_db_fixture():
    # Bind this module's engine per test so a sibling module's override cannot win.
    app.dependency_overrides[get_session] = override_get_session
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        user = User(id=1, full_name="Test User", email="test@example.com", phone="+911234567890")
        session.add(user)
        ride = Ride(id=1, rider_id=user.id, estimated_fare=200.0, estimated_distance_km=15.0, status="COMPLETED")
        session.add(ride)
        payment = Payment(
            id=1,
            ride_id=ride.id,
            user_id=user.id,
            amount=200.0,
            currency="INR",
            status="created",
            payment_method="UPI",
            transaction_ref="",
            receipt_url="",
        )
        session.add(payment)
        session.commit()
    yield
    SQLModel.metadata.drop_all(engine)
    app.dependency_overrides.pop(get_session, None)

def generate_signature(payload: dict, secret: str) -> str:
    payload_str = json.dumps(payload, separators=(",", ":"))
    return hmac.new(secret.encode(), payload_str.encode(), hashlib.sha256).hexdigest()

def test_razorpay_webhook_success(setup_db, monkeypatch):
    # Mock secret retrieval – in production it would be an env var
    test_secret = "test_secret"
    monkeypatch.setitem(app.state.__dict__, "razorpay_webhook_secret", test_secret)

    # Simulate Razorpay payload
    payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_12345",
                    "order_id": "order_test_001",
                    "amount": 20000,  # paise
                    "currency": "INR",
                    "status": "captured",
                    "email": "test@example.com",
                    "contact": "+911234567890",
                }
            }
        },
    }
    signature = generate_signature(payload, test_secret)
    headers = {"X-Razorpay-Signature": signature}

    response = client.post("/api/v1/payments/webhook", json=payload, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Payment status updated"
    # Verify DB updated
    with Session(engine) as sess:
        payment = sess.get(Payment, 1)
        assert payment.status == "completed"
        assert payment.transaction_ref == "pay_12345"
