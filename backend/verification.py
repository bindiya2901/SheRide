from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from database import get_session
from models import AuditLog, User, VerificationRecord
from security import get_current_user, require_role

router = APIRouter(prefix="/api/v1/verification", tags=["Identity Verification"])

try:
    from .aws_rekognition import rekognition_service
except ImportError:
    from aws_rekognition import rekognition_service

# Paper's experimental weights: w1 + w2 + w3 = 1.0
W1_FACE = 0.5
W2_DOCUMENT = 0.3
W3_SIGNAL = 0.2


class SubmitVerificationRequest(BaseModel):
    document_type: str = Field(default="driving_license", description="driving_license, voter_id, or passport")
    document_url: str = Field(description="URL to uploaded document in private storage")
    selfie_url: Optional[str] = "https://sheride.storage/private/selfies/sample_selfie.jpg"
    consent_given: bool = Field(description="Explicit user consent for identity verification")
    selfie_base64: Optional[str] = None
    document_image_base64: Optional[str] = None


class AdminReviewVerificationRequest(BaseModel):
    status: str = Field(description="'approved' or 'rejected'")
    review_notes: Optional[str] = None


@router.post("/submit", status_code=status.HTTP_201_CREATED)
def submit_verification(
    request: SubmitVerificationRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    if not request.consent_given:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User consent is required before processing identity documents.",
        )

    # Perform AWS Rekognition CompareFaces call
    import base64
    selfie_bytes = b"selfie_bytes"
    doc_bytes = b"doc_bytes"
    if request.selfie_base64:
        try:
            selfie_bytes = base64.b64decode(request.selfie_base64)
        except Exception:
            pass
    if request.document_image_base64:
        try:
            doc_bytes = base64.b64decode(request.document_image_base64)
        except Exception:
            pass

    rekog_res = rekognition_service.compare_faces(
        selfie_bytes=selfie_bytes,
        document_photo_bytes=doc_bytes,
        similarity_threshold=80.0,
    )

    rekog_status = rekog_res.get("status", "VERIFICATION_PENDING")
    is_live_match = rekog_res.get("success", False) and rekog_res.get("matched", False)
    similarity = rekog_res.get("similarity", 0.0)
    face_score = round(similarity / 100.0, 3)
    doc_score = 0.950 if request.document_url else 0.0
    signal_score = 1.000

    composite_v = round(
        (W1_FACE * face_score) + (W2_DOCUMENT * doc_score) + (W3_SIGNAL * signal_score),
        3
    )

    verification_status = "manual_review"
    review_notes = (
        f"AWS Rekognition status: {rekog_status} (similarity: {similarity}%). "
        f"{rekog_res.get('note', '')}. Placed in administrator manual review queue."
    )

    record = VerificationRecord(
        user_id=current_user.id,
        document_type=request.document_type,
        document_url=request.document_url,
        selfie_url=request.selfie_url,
        face_score=face_score,
        document_score=doc_score,
        signal_score=signal_score,
        composite_score=composite_v,
        status=verification_status,
        review_notes=review_notes,
    )
    session.add(record)
    session.commit()
    session.refresh(record)

    return {
        "message": "Verification submitted. Record placed in manual review queue.",
        "record_id": record.id,
        "experimental_score": {
            "formula": "V = w1*F + w2*D + w3*G",
            "weights": {"w1": W1_FACE, "w2": W2_DOCUMENT, "w3": W3_SIGNAL},
            "signals": {"face_score": face_score, "document_score": doc_score, "aux_signal": signal_score},
            "composite_score": composite_v,
            "percentage": f"{round(composite_v * 100, 1)}%",
        },
        "status": record.status,
        "review_notes": record.review_notes,
    }


@router.get("/status")
def get_verification_status(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    record = session.exec(
        select(VerificationRecord)
        .where(VerificationRecord.user_id == current_user.id)
        .order_by(VerificationRecord.created_at.desc())
    ).first()

    if not record:
        return {
            "has_submitted": False,
            "is_verified": current_user.is_verified,
            "status": "not_submitted",
        }

    return {
        "has_submitted": True,
        "record_id": record.id,
        "document_type": record.document_type,
        "status": record.status,
        "composite_score": record.composite_score,
        "review_notes": record.review_notes,
        "is_verified": current_user.is_verified,
        "created_at": record.created_at,
        "reviewed_at": record.reviewed_at,
    }


@router.get("/admin/queue")
def list_verification_queue(
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    records = session.exec(
        select(VerificationRecord).order_by(VerificationRecord.created_at.desc())
    ).all()

    results = []
    for r in records:
        u = session.get(User, r.user_id)
        results.append({
            "id": r.id,
            "user_id": r.user_id,
            "user_name": u.full_name if u else "User",
            "user_email": u.email if u else "",
            "document_type": r.document_type,
            "composite_score": r.composite_score,
            "status": r.status,
            "review_notes": r.review_notes,
            "created_at": r.created_at,
            "reviewed_at": r.reviewed_at,
        })
    return results


@router.post("/admin/{record_id}/review")
def admin_review_verification(
    record_id: int,
    request: AdminReviewVerificationRequest,
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    record = session.get(VerificationRecord, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Verification record not found")

    new_status = request.status.lower().strip()
    if new_status not in ["approved", "rejected"]:
        raise HTTPException(status_code=400, detail="Status must be 'approved' or 'rejected'")

    record.status = new_status
    record.reviewed_at = datetime.now(timezone.utc)
    record.review_notes = request.review_notes or f"Reviewed and {new_status} by administrator."

    user = session.get(User, record.user_id)
    if user:
        user.is_verified = (new_status == "approved")
        session.add(user)

    audit = AuditLog(
        user_id=admin.id,
        action=f"VERIFICATION_{new_status.upper()}",
        target_type="VerificationRecord",
        target_id=str(record.id),
        details_json=f'{{"user_id": {record.user_id}, "composite_score": {record.composite_score}}}',
    )
    session.add(audit)
    session.add(record)
    session.commit()

    return {
        "message": f"Verification record marked as {new_status}.",
        "record_id": record.id,
        "status": record.status,
        "user_is_verified": user.is_verified if user else False,
    }
