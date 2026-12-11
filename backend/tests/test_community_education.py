"""Community, education and AI help-desk regression.

These screens are driven entirely by these payloads, and two field names had
already drifted between backend and web client (``members_count`` vs
``member_count``, ``likes_count`` vs ``like_count``), so the UI silently showed
zeroes. These tests pin the shapes the UI reads plus the rules that matter:
a member's like toggles only their own like, a best quiz score never regresses,
the SheFix library is readable without signing in, and the help desk needs a user.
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


def test_tribe_join_flips_the_membership_flag_the_ui_reads(seeded):
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)
    _as(rider)

    created = client.post(
        "/api/v1/community/tribes",
        json={
            "name": "Night Owls Bengaluru",
            "description": "Late-shift riders who look out for each other.",
            "category": "Night Commute",
        },
    )
    assert created.status_code == 201, created.text

    tribes = client.get("/api/v1/community/tribes").json()
    tribe = next(t for t in tribes if t["name"] == "Night Owls Bengaluru")
    # Field names the web client renders must exist exactly as spelled.
    assert {"id", "name", "description", "members_count", "is_member"} <= set(tribe)
    # The creator is a member from the start, and the count agrees.
    assert tribe["is_member"] is True
    assert tribe["members_count"] == 1

    # A second member starts outside the tribe and joins through the UI action.
    _as(driver_user)
    tribes = client.get("/api/v1/community/tribes").json()
    tribe = next(t for t in tribes if t["name"] == "Night Owls Bengaluru")
    assert tribe["is_member"] is False

    joined = client.post(f"/api/v1/community/tribes/{tribe['id']}/join")
    assert joined.status_code == 200, joined.text

    tribes = client.get("/api/v1/community/tribes").json()
    tribe = next(t for t in tribes if t["id"] == tribe["id"])
    assert tribe["is_member"] is True
    assert tribe["members_count"] == 2

    # Joining twice must not inflate the count or error out.
    again = client.post(f"/api/v1/community/tribes/{tribe['id']}/join")
    assert again.status_code == 200
    tribes = client.get("/api/v1/community/tribes").json()
    assert next(t for t in tribes if t["id"] == tribe["id"])["members_count"] == 2


def test_post_lifecycle_feed_like_and_comment(seeded):
    rider = _user("rider@sheride.app")
    driver_user = _user("driver@sheride.app")
    client = TestClient(app)
    _as(rider)

    created = client.post(
        "/api/v1/community/posts",
        json={
            "title": "Well-lit pickup corner near Indiranagar",
            "content": "Sharing the safest corner for late-night pickups with clear CCTV cover.",
            "category": "Safety Tip",
        },
    )
    assert created.status_code == 201, created.text
    post_id = created.json()["post_id"]

    feed = client.get("/api/v1/community/posts").json()
    post = next(p for p in feed if p["id"] == post_id)
    assert post["title"].startswith("Well-lit")
    assert post["author_name"], "the UI prints author_name; it must not be blank"
    assert post["likes_count"] == 0
    assert post["is_liked"] is False

    liked = client.post(f"/api/v1/community/posts/{post_id}/like").json()
    assert liked == {"is_liked": True, "likes_count": 1}

    _as(driver_user)
    second = client.post(f"/api/v1/community/posts/{post_id}/like").json()
    assert second == {"is_liked": True, "likes_count": 2}

    # A like toggles only the acting user's own like.
    _as(rider)
    unliked = client.post(f"/api/v1/community/posts/{post_id}/like").json()
    assert unliked == {"is_liked": False, "likes_count": 1}

    _as(driver_user)
    commented = client.post(
        f"/api/v1/community/posts/{post_id}/comments",
        json={"comment": "Adding this to my usual route, thank you."},
    )
    assert commented.status_code == 201, commented.text

    comments = client.get(f"/api/v1/community/posts/{post_id}/comments").json()
    assert [c["comment"] for c in comments] == ["Adding this to my usual route, thank you."]
    assert comments[0]["user_name"]

    feed = client.get("/api/v1/community/posts").json()
    post = next(p for p in feed if p["id"] == post_id)
    assert post["likes_count"] == 1
    assert post["comments_count"] == 1


def test_short_post_is_rejected_before_it_reaches_the_feed(seeded):
    client = TestClient(app)
    _as(_user("rider@sheride.app"))
    rejected = client.post("/api/v1/community/posts", json={"title": "ab", "content": "short"})
    assert rejected.status_code == 422, rejected.text


def test_lesson_progress_keeps_the_best_quiz_score(seeded):
    rider = _user("rider@sheride.app")
    client = TestClient(app)
    _as(rider)

    lessons = client.get("/api/v1/education/lessons").json()
    assert lessons, "demo seed published no driving lessons"
    lesson = lessons[0]
    assert {"id", "title", "category", "description", "duration_minutes", "completed"} <= set(lesson)
    assert lesson["completed"] is False

    first = client.post(
        f"/api/v1/education/lessons/{lesson['id']}/progress",
        json={"completed": False, "quiz_score": 70},
    )
    assert first.status_code == 200, first.text
    assert first.json()["quiz_score"] == 70

    better = client.post(
        f"/api/v1/education/lessons/{lesson['id']}/progress",
        json={"completed": True, "quiz_score": 90},
    )
    assert better.json()["completed"] is True
    assert better.json()["quiz_score"] == 90

    regressed = client.post(
        f"/api/v1/education/lessons/{lesson['id']}/progress",
        json={"completed": True, "quiz_score": 40},
    )
    assert regressed.json()["quiz_score"] == 90, "a weaker retake must not overwrite the best score"

    listed = next(l for l in client.get("/api/v1/education/lessons").json() if l["id"] == lesson["id"])
    assert listed["completed"] is True
    assert listed["quiz_score"] == 90


def test_shefix_library_reads_without_signing_in(seeded):
    client = TestClient(app)
    app.dependency_overrides.pop(get_current_user, None)

    response = client.get("/api/v1/education/shefix/articles")
    assert response.status_code == 200, response.text
    articles = response.json()
    assert articles, "demo seed published no SheFix guides"
    assert {"id", "title", "category", "summary", "content_markdown", "disclaimer"} <= set(articles[0])
    assert "does not replace" in articles[0]["disclaimer"]


def test_ai_helpdesk_answers_trip_guardian_questions_and_requires_auth(seeded):
    client = TestClient(app)

    app.dependency_overrides.pop(get_current_user, None)
    anonymous = client.post("/api/v1/ai/chat", json={"message": "hello"})
    assert anonymous.status_code in (401, 403), anonymous.text

    _as(_user("rider@sheride.app"))
    reply = client.post("/api/v1/ai/chat", json={"message": "How does Trip Guardian work?"})
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert body["role"] == "assistant"
    assert "guardian" in body["reply"].lower(), body["reply"]
    assert body["disclaimer"], "the help desk must always carry the emergency disclaimer"

    blank = client.post("/api/v1/ai/chat", json={"message": ""})
    assert blank.status_code == 422
