import json
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from database import get_session
from models import DrivingLesson, LessonProgress, SheFixArticle, SheFixRequest, User
from security import get_current_user

router = APIRouter(prefix="/api/v1/education", tags=["Learn Driving & SheFix"])


class SubmitQuizProgressRequest(BaseModel):
    quiz_score: int = Field(ge=0, le=100)
    completed: bool = Field(default=True)


class CreateSheFixRequest(BaseModel):
    issue_category: str = Field(description="tyres, battery, fuel, engine, accident or other")
    description: str = Field(min_length=5, max_length=1000)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    ride_id: Optional[int] = None


class UpdateSheFixRequest(BaseModel):
    status: str = Field(description="'resolved' or 'cancelled'")


SHEFIX_CATEGORIES = {"tyres", "battery", "fuel", "engine", "accident", "other"}


# ==========================================
# Learn Driving Endpoints
# ==========================================

@router.get("/lessons")
def list_driving_lessons(
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    query = select(DrivingLesson)
    if category:
        query = query.where(DrivingLesson.category == category)

    lessons = session.exec(query.order_by(DrivingLesson.order_index.asc())).all()
    results = []
    for l in lessons:
        progress = session.exec(
            select(LessonProgress).where(
                LessonProgress.lesson_id == l.id,
                LessonProgress.user_id == current_user.id,
            )
        ).first()

        quiz_data = None
        if l.quiz_json:
            try:
                quiz_data = json.loads(l.quiz_json)
            except Exception:
                pass

        results.append({
            "id": l.id,
            "title": l.title,
            "category": l.category,
            "description": l.description,
            "duration_minutes": l.duration_minutes,
            "order_index": l.order_index,
            "quiz": quiz_data,
            "completed": progress.completed if progress else False,
            "quiz_score": progress.quiz_score if progress else None,
        })
    return results


@router.get("/lessons/{lesson_id}")
def get_lesson_detail(
    lesson_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    lesson = session.get(DrivingLesson, lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")

    progress = session.exec(
        select(LessonProgress).where(
            LessonProgress.lesson_id == lesson.id,
            LessonProgress.user_id == current_user.id,
        )
    ).first()

    quiz_data = None
    if lesson.quiz_json:
        try:
            quiz_data = json.loads(lesson.quiz_json)
        except Exception:
            pass

    return {
        "id": lesson.id,
        "title": lesson.title,
        "category": lesson.category,
        "description": lesson.description,
        "duration_minutes": lesson.duration_minutes,
        "content_markdown": lesson.content_markdown,
        "quiz": quiz_data,
        "completed": progress.completed if progress else False,
        "quiz_score": progress.quiz_score if progress else None,
    }


@router.post("/lessons/{lesson_id}/progress")
def update_lesson_progress(
    lesson_id: int,
    request: SubmitQuizProgressRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    lesson = session.get(DrivingLesson, lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")

    progress = session.exec(
        select(LessonProgress).where(
            LessonProgress.lesson_id == lesson.id,
            LessonProgress.user_id == current_user.id,
        )
    ).first()

    if not progress:
        progress = LessonProgress(
            user_id=current_user.id,
            lesson_id=lesson.id,
            completed=request.completed,
            quiz_score=request.quiz_score,
            completed_at=datetime.now(timezone.utc) if request.completed else None,
        )
    else:
        progress.completed = request.completed
        progress.quiz_score = max(progress.quiz_score or 0, request.quiz_score)
        if request.completed and not progress.completed_at:
            progress.completed_at = datetime.now(timezone.utc)

    session.add(progress)
    session.commit()
    session.refresh(progress)

    return {
        "message": "Lesson progress saved successfully.",
        "lesson_id": lesson.id,
        "completed": progress.completed,
        "quiz_score": progress.quiz_score,
    }


# ==========================================
# SheFix Vehicle Assistance Endpoints
# ==========================================

@router.get("/shefix/articles")
def list_shefix_articles(
    category: Optional[str] = None,
    session: Session = Depends(get_session),
):
    query = select(SheFixArticle)
    if category:
        query = query.where(SheFixArticle.category == category)

    articles = session.exec(query.order_by(SheFixArticle.priority_order.asc())).all()
    return [
        {
            "id": a.id,
            "title": a.title,
            "category": a.category,
            "summary": a.summary,
            "content_markdown": a.content_markdown,
            "priority_order": a.priority_order,
            "disclaimer": "SheFix provides practical emergency guidance and basic maintenance tips. It does not replace a professional mechanic or emergency roadside service.",
        }
        for a in articles
    ]


def _shefix_request_payload(r: SheFixRequest) -> dict:
    return {
        "id": r.id,
        "ride_id": r.ride_id,
        "issue_category": r.issue_category,
        "description": r.description,
        "latitude": r.latitude,
        "longitude": r.longitude,
        "status": r.status,
        "created_at": r.created_at,
        "resolved_at": r.resolved_at,
    }


@router.post("/shefix/requests", status_code=status.HTTP_201_CREATED)
def create_shefix_request(
    request: CreateSheFixRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Ask for roadside / basic-repair assistance after a breakdown."""
    category = request.issue_category.strip().lower()
    if category not in SHEFIX_CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Issue category must be one of: {', '.join(sorted(SHEFIX_CATEGORIES))}",
        )

    description = request.description.strip()
    if len(description) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Describe the problem in a few words.",
        )

    record = SheFixRequest(
        user_id=current_user.id,
        ride_id=request.ride_id,
        issue_category=category,
        description=description,
        latitude=request.latitude,
        longitude=request.longitude,
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return _shefix_request_payload(record)


@router.get("/shefix/requests")
def list_shefix_requests(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """A woman only ever sees her own assistance requests."""
    records = session.exec(
        select(SheFixRequest)
        .where(SheFixRequest.user_id == current_user.id)
        .order_by(SheFixRequest.created_at.desc())
    ).all()
    return [_shefix_request_payload(r) for r in records]


@router.post("/shefix/requests/{request_id}/status")
def update_shefix_request_status(
    request_id: int,
    request: UpdateSheFixRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    record = session.get(SheFixRequest, request_id)
    if not record or record.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="SheFix request not found")

    new_status = request.status.strip().lower()
    if new_status not in ("resolved", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Status must be 'resolved' or 'cancelled'.",
        )

    record.status = new_status
    record.resolved_at = datetime.now(timezone.utc)
    session.add(record)
    session.commit()
    session.refresh(record)
    return _shefix_request_payload(record)
