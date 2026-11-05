from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from database import get_session
from models import CommunityComment, CommunityLike, CommunityPost, Tribe, TribeMember, User
from security import get_current_user

router = APIRouter(prefix="/api/v1/community", tags=["Ride Tribes & Community"])


class CreatePostRequest(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    content: str = Field(min_length=5, max_length=2000)
    category: Optional[str] = "Safety Tip"
    tribe_id: Optional[int] = None
    image_url: Optional[str] = None


class AddCommentRequest(BaseModel):
    comment: str = Field(min_length=1, max_length=500)


class CreateTribeRequest(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    description: str = Field(min_length=5, max_length=500)
    category: Optional[str] = "Night Commute"


# ==========================================
# Tribes Endpoints
# ==========================================

@router.get("/tribes")
def list_tribes(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    tribes = session.exec(select(Tribe)).all()
    results = []
    for t in tribes:
        # Check if current user is member
        member = session.exec(
            select(TribeMember).where(
                TribeMember.tribe_id == t.id,
                TribeMember.user_id == current_user.id,
            )
        ).first()
        results.append({
            "id": t.id,
            "name": t.name,
            "description": t.description,
            "category": t.category,
            "members_count": t.members_count,
            "is_member": member is not None,
        })
    return results


@router.post("/tribes", status_code=status.HTTP_201_CREATED)
def create_tribe(
    request: CreateTribeRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    existing = session.exec(select(Tribe).where(Tribe.name == request.name.strip())).first()
    if existing:
        raise HTTPException(status_code=409, detail="A tribe with this name already exists")

    tribe = Tribe(
        name=request.name.strip(),
        description=request.description.strip(),
        category=request.category or "General",
        creator_id=current_user.id,
        members_count=1,
    )
    session.add(tribe)
    session.commit()
    session.refresh(tribe)

    member = TribeMember(tribe_id=tribe.id, user_id=current_user.id, role="leader")
    session.add(member)
    session.commit()

    return {"message": "Tribe created successfully", "tribe": tribe}


@router.post("/tribes/{tribe_id}/join")
def join_tribe(
    tribe_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    tribe = session.get(Tribe, tribe_id)
    if not tribe:
        raise HTTPException(status_code=404, detail="Tribe not found")

    existing = session.exec(
        select(TribeMember).where(
            TribeMember.tribe_id == tribe.id,
            TribeMember.user_id == current_user.id,
        )
    ).first()

    if existing:
        return {"message": "Already a member of this tribe"}

    member = TribeMember(tribe_id=tribe.id, user_id=current_user.id, role="member")
    tribe.members_count += 1
    session.add(member)
    session.add(tribe)
    session.commit()

    return {"message": f"Successfully joined {tribe.name}"}


# ==========================================
# Community Feed & Posts Endpoints
# ==========================================

@router.get("/posts")
def get_community_feed(
    tribe_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    query = select(CommunityPost).where(CommunityPost.is_reported == False)
    if tribe_id:
        query = query.where(CommunityPost.tribe_id == tribe_id)

    posts = session.exec(query.order_by(CommunityPost.created_at.desc())).all()
    results = []
    for p in posts:
        author = session.get(User, p.user_id)
        # Check if user liked this
        liked = session.exec(
            select(CommunityLike).where(
                CommunityLike.post_id == p.id,
                CommunityLike.user_id == current_user.id,
            )
        ).first() is not None

        results.append({
            "id": p.id,
            "title": p.title,
            "content": p.content,
            "category": p.category,
            "image_url": p.image_url,
            "author_name": author.full_name if author else "Community Member",
            "author_id": p.user_id,
            "likes_count": p.likes_count,
            "comments_count": p.comments_count,
            "is_liked": liked,
            "created_at": p.created_at,
        })
    return results


@router.post("/posts", status_code=status.HTTP_201_CREATED)
def create_community_post(
    request: CreatePostRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    post = CommunityPost(
        user_id=current_user.id,
        tribe_id=request.tribe_id,
        title=request.title.strip(),
        content=request.content.strip(),
        category=request.category or "Safety Tip",
        image_url=request.image_url,
    )
    session.add(post)
    session.commit()
    session.refresh(post)

    return {"message": "Post published to community feed.", "post_id": post.id}


@router.post("/posts/{post_id}/like")
def toggle_like_post(
    post_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    post = session.get(CommunityPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    like = session.exec(
        select(CommunityLike).where(
            CommunityLike.post_id == post.id,
            CommunityLike.user_id == current_user.id,
        )
    ).first()

    if like:
        session.delete(like)
        post.likes_count = max(post.likes_count - 1, 0)
        session.add(post)
        session.commit()
        return {"is_liked": False, "likes_count": post.likes_count}
    else:
        new_like = CommunityLike(post_id=post.id, user_id=current_user.id)
        post.likes_count += 1
        session.add(new_like)
        session.add(post)
        session.commit()
        return {"is_liked": True, "likes_count": post.likes_count}


@router.get("/posts/{post_id}/comments")
def get_comments(
    post_id: int,
    session: Session = Depends(get_session),
):
    comments = session.exec(
        select(CommunityComment)
        .where(CommunityComment.post_id == post_id)
        .order_by(CommunityComment.created_at.asc())
    ).all()

    results = []
    for c in comments:
        u = session.get(User, c.user_id)
        results.append({
            "id": c.id,
            "user_id": c.user_id,
            "user_name": u.full_name if u else "User",
            "comment": c.comment,
            "created_at": c.created_at,
        })
    return results


@router.post("/posts/{post_id}/comments", status_code=status.HTTP_201_CREATED)
def add_comment(
    post_id: int,
    request: AddCommentRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    post = session.get(CommunityPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    comment = CommunityComment(
        post_id=post.id,
        user_id=current_user.id,
        comment=request.comment.strip(),
    )
    post.comments_count += 1
    session.add(comment)
    session.add(post)
    session.commit()
    session.refresh(comment)

    return {"message": "Comment added successfully", "comment_id": comment.id}


@router.post("/posts/{post_id}/report")
def report_post(
    post_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    post = session.get(CommunityPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    post.is_reported = True
    session.add(post)
    session.commit()

    return {"message": "Post reported to moderation team for review."}
