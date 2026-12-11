"""Identity verification and SheFix roadside-assistance regression.

Both modules had a backend but no client surface, and the SheFix assistance
requests described in the spec did not exist at all. These tests pin the rules
that actually matter for a women-only safety product:

* a verification submission without explicit consent is refused (400);
* the composite score stays inside the paper's weights (0..1) and the record
  lands in manual review rather than being auto-approved;
* only an admin can read the review queue or approve a record, and approval is
  what flips ``User.is_verified``;
* a SheFix request is visible only to the woman who created it, and nobody else
  can resolve or cancel it;
* both endpoints require an authenticated user.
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
from models import Driver, DriverApplication, User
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
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(seed, "engine", engine)
    seed.seed_demo_data()
    yield
    app.dependency_overrides.clear()


def _user_by_role(role: str) -> User:
    with Session(engine) as session:
        user = session.exec(select(User).where(User.role == role)).first()
        assert user is not None, f"no seeded user with role {role}"
        return user


def _fresh(user_id: int) -> User:
    with Session(engine) as session:
        user = session.get(User, user_id)
        assert user is not None
        return user


def _new_rider(email: str) -> User:
    with Session(engine) as session:
        user = User(
            full_name="Second Rider",
            email=email,
            phone="9000000001",
            password_hash="not-a-real-hash",
            role="rider",
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user


def _as(user: User) -> None:
    app.dependency_overrides[get_current_user] = lambda: user


def _client() -> TestClient:
    return TestClient(app)


def _submit_verification(client: TestClient, consent: bool = True):
    return client.post(
        "/api/v1/verification/submit",
        json={
            "document_type": "driving_license",
            "document_url": "https://sheride.storage/private/documents/dl.jpg",
            "consent_given": consent,
        },
    )


# --------------------------------------------------------------------------
# Identity verification
# --------------------------------------------------------------------------


def test_verification_refuses_missing_consent_and_scores_the_submission(seeded):
    # A fresh rider, so the "not verified yet" state is real rather than seeded.
    rider = _new_rider("verify.me@example.com")
    _as(rider)
    client = _client()

    refused = _submit_verification(client, consent=False)
    assert refused.status_code == 400
    assert "consent" in refused.json()["detail"].lower()

    before = client.get("/api/v1/verification/status").json()
    assert before["has_submitted"] is False
    assert before["status"] == "not_submitted"

    submitted = _submit_verification(client, consent=True)
    assert submitted.status_code == 201
    body = submitted.json()

    # Manual review, never an automatic approval.
    assert body["status"] == "manual_review"
    assert body["record_id"]

    score = body["experimental_score"]
    assert score["formula"] == "V = w1*F + w2*D + w3*G"
    assert 0.0 <= score["composite_score"] <= 1.0
    # w2*document + w3*signal already put a document-backed record above zero.
    assert score["composite_score"] > 0.0

    after = client.get("/api/v1/verification/status").json()
    assert after["has_submitted"] is True
    assert after["status"] == "manual_review"
    assert after["record_id"] == body["record_id"]
    assert after["is_verified"] is False


# --------------------------------------------------------------------------
# Admin console review surfaces
# --------------------------------------------------------------------------


def test_verification_queue_requires_admin_and_exposes_console_fields(seeded):
    rider = _new_rider("queue.fields@example.com")
    _as(rider)
    assert _client().get("/api/v1/verification/admin/queue").status_code == 403

    submitted = _submit_verification(_client(), consent=True).json()

    admin = _user_by_role("admin")
    _as(admin)
    client = _client()
    rows = client.get("/api/v1/verification/admin/queue").json()
    row = next(r for r in rows if r["id"] == submitted["record_id"])

    # Exactly the keys the admin console table renders.
    assert row["user_email"] == "queue.fields@example.com"
    assert row["user_name"]
    assert row["document_type"] == "driving_license"
    assert 0.0 <= row["composite_score"] <= 1.0
    assert row["status"] == "manual_review"

    reviewed = client.post(
        f"/api/v1/verification/admin/{row['id']}/review",
        json={"status": "approved", "review_notes": "DL photo matches the selfie."},
    )
    assert reviewed.status_code == 200
    assert _fresh(rider.id).is_verified is True


def test_admin_driver_application_review_promotes_the_applicant(seeded):
    with Session(engine) as session:
        applicant = User(
            full_name="Applicant Driver",
            email="applicant.driver@example.com",
            phone="9000000002",
            password_hash="not-a-real-hash",
            role="rider",
        )
        session.add(applicant)
        session.commit()
        session.refresh(applicant)
        application = DriverApplication(
            user_id=applicant.id,
            vehicle_type="car",
            vehicle_number="KA01AB1234",
            license_number="KA0120201234567",
            status="pending",
        )
        session.add(application)
        session.commit()
        session.refresh(application)
        application_id = application.id
        applicant_id = applicant.id

    # A non-admin can neither list nor review applications.
    _as(_new_rider("nosy.rider@example.com"))
    assert _client().get("/api/v1/drivers/applications").status_code == 403

    admin = _user_by_role("admin")
    _as(admin)
    client = _client()

    listed = client.get("/api/v1/drivers/applications").json()
    row = next(a for a in listed if a["id"] == application_id)
    assert row["applicant_name"] == "Applicant Driver"
    assert row["applicant_email"] == "applicant.driver@example.com"
    assert row["vehicle_type"] == "car"
    assert row["vehicle_number"] == "KA01AB1234"
    assert row["status"] == "pending"

    approved = client.post(
        f"/api/v1/drivers/applications/{application_id}/review",
        json={"status": "approved"},
    )
    assert approved.status_code == 200

    with Session(engine) as session:
        refreshed = session.get(DriverApplication, application_id)
        assert refreshed.status == "approved"
        assert refreshed.rejection_reason is None
        promoted = session.get(User, applicant_id)
        assert promoted.role == "driver"
        driver = session.exec(select(Driver).where(Driver.user_id == applicant_id)).first()
        assert driver is not None and driver.approved is True


def test_only_an_admin_can_review_and_approval_verifies_the_user(seeded):
    rider = _user_by_role("rider")
    admin = _user_by_role("admin")

    _as(rider)
    client = _client()
    record_id = _submit_verification(client, consent=True).json()["record_id"]

    # A rider must not see or decide the review queue.
    assert client.get("/api/v1/verification/admin/queue").status_code == 403
    assert (
        client.post(
            f"/api/v1/verification/admin/{record_id}/review",
            json={"status": "approved"},
        ).status_code
        == 403
    )

    _as(admin)
    queue = client.get("/api/v1/verification/admin/queue").json()
    mine = next(item for item in queue if item["user_id"] == rider.id)
    assert mine["status"] == "manual_review"
    assert mine["user_email"]

    rejected_status = client.post(
        f"/api/v1/verification/admin/{mine['id']}/review",
        json={"status": "maybe"},
    )
    assert rejected_status.status_code == 400

    approved = client.post(
        f"/api/v1/verification/admin/{mine['id']}/review",
        json={"status": "approved", "review_notes": "Document and selfie match."},
    )
    assert approved.status_code == 200
    assert approved.json()["record_id"] == mine["id"]

    assert _fresh(rider.id).is_verified is True

    _as(_fresh(rider.id))
    status = client.get("/api/v1/verification/status").json()
    assert status["status"] == "approved"
    assert status["is_verified"] is True
    assert status["review_notes"] == "Document and selfie match."


def test_verification_requires_authentication(seeded):
    # No dependency override: the real security dependency must reject this.
    response = _client().get("/api/v1/verification/status")
    assert response.status_code in (401, 403)


# --------------------------------------------------------------------------
# SheFix roadside assistance
# --------------------------------------------------------------------------


def test_shefix_request_lifecycle_is_private_to_the_woman_who_asked(seeded):
    rider = _user_by_role("rider")
    _as(rider)
    client = _client()

    unknown_category = client.post(
        "/api/v1/education/shefix/requests",
        json={"issue_category": "rocket", "description": "Engine fell out"},
    )
    assert unknown_category.status_code == 400

    too_short = client.post(
        "/api/v1/education/shefix/requests",
        json={"issue_category": "tyres", "description": "hmm"},
    )
    assert too_short.status_code in (400, 422)

    created = client.post(
        "/api/v1/education/shefix/requests",
        json={
            "issue_category": "Tyres",
            "description": "Flat tyre near Indiranagar, no spare",
            "latitude": 12.9719,
            "longitude": 77.6412,
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["issue_category"] == "tyres"  # normalised for the UI badge
    assert body["status"] == "pending"
    assert body["resolved_at"] is None
    assert body["latitude"] == pytest.approx(12.9719)

    mine = client.get("/api/v1/education/shefix/requests").json()
    assert [item["id"] for item in mine] == [body["id"]]

    # A different woman sees her own (empty) history, not this request.
    other = _new_rider("second.rider@example.com")
    _as(other)
    assert client.get("/api/v1/education/shefix/requests").json() == []
    assert (
        client.post(
            f"/api/v1/education/shefix/requests/{body['id']}/status",
            json={"status": "resolved"},
        ).status_code
        == 404
    )

    _as(rider)
    bad_status = client.post(
        f"/api/v1/education/shefix/requests/{body['id']}/status",
        json={"status": "exploded"},
    )
    assert bad_status.status_code == 400

    resolved = client.post(
        f"/api/v1/education/shefix/requests/{body['id']}/status",
        json={"status": "resolved"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolved_at"] is not None


def test_shefix_requests_require_authentication(seeded):
    response = _client().get("/api/v1/education/shefix/requests")
    assert response.status_code in (401, 403)


def test_shefix_article_library_stays_public(seeded):
    """The repair library is reference content, readable before signing in."""
    articles = _client().get("/api/v1/education/shefix/articles")
    assert articles.status_code == 200
    payload = articles.json()
    assert isinstance(payload, list)
    assert payload, "seeded SheFix articles should not be empty"
    assert payload[0]["disclaimer"]
