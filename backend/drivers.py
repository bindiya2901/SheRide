import base64
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from database import get_session
from models import Driver, DriverApplication, User, Vehicle, AuditLog, VerificationRecord
from security import get_current_user, require_role
try:
    from .aws_rekognition import rekognition_service
except ImportError:
    from aws_rekognition import rekognition_service

router = APIRouter(prefix="/api/v1/drivers", tags=["Drivers"])


class DriverApplicationRequest(BaseModel):
    vehicle_type: str = Field(description="bike, auto, or car")
    vehicle_number: str = Field(min_length=5, max_length=20)
    license_number: str = Field(min_length=5, max_length=30)
    document_url: Optional[str] = "https://sheride.storage/private/docs/sample_dl.pdf"
    aadhaar_number: Optional[str] = None
    aadhaar_url: Optional[str] = "https://sheride.storage/private/docs/sample_aadhaar.pdf"
    selfie_url: Optional[str] = "https://sheride.storage/private/selfies/sample_selfie.jpg"
    selfie_base64: Optional[str] = None
    document_image_base64: Optional[str] = None


class ReviewApplicationRequest(BaseModel):
    status: str = Field(description="'approved' or 'rejected'")
    rejection_reason: Optional[str] = None


class ToggleOnlineRequest(BaseModel):
    is_online: bool
    latitude: Optional[float] = None
    longitude: Optional[float] = None


@router.post("/apply")
def apply_to_be_driver(
    request: DriverApplicationRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    existing_app = session.exec(
        select(DriverApplication).where(DriverApplication.user_id == current_user.id)
    ).first()

    if existing_app and existing_app.status == "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a pending driver application under review.",
        )

    if existing_app and existing_app.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your driver account is already approved.",
        )

    # Perform AWS Rekognition face comparison between live selfie and document photo
    similarity_score = 0.0
    match_status = "pending"

    # Decode bytes if provided, or use mock payload
    selfie_bytes = b"sample_selfie_image_bytes"
    doc_bytes = b"sample_document_image_bytes"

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

    # Call AWS Rekognition CompareFaces
    rekog_result = rekognition_service.compare_faces(
        selfie_bytes=selfie_bytes,
        document_photo_bytes=doc_bytes,
        similarity_threshold=80.0,
    )

    similarity_score = rekog_result.get("similarity", 0.0)
    match_status = rekog_result.get("status", "pending")

    # If rejected previously, allow re-submission
    if existing_app and existing_app.status == "rejected":
        existing_app.vehicle_type = request.vehicle_type.lower()
        existing_app.vehicle_number = request.vehicle_number.upper().strip()
        existing_app.license_number = request.license_number.upper().strip()
        existing_app.document_url = request.document_url
        existing_app.aadhaar_number = request.aadhaar_number
        existing_app.aadhaar_url = request.aadhaar_url
        existing_app.selfie_url = request.selfie_url
        existing_app.face_similarity_score = similarity_score
        existing_app.face_match_status = match_status
        existing_app.status = "pending"
        existing_app.rejection_reason = None
        existing_app.created_at = datetime.now(timezone.utc)
        session.add(existing_app)
        session.commit()
        session.refresh(existing_app)
        return {
            "message": "Driver application re-submitted successfully for admin review.",
            "application_id": existing_app.id,
            "status": existing_app.status,
            "face_similarity_score": similarity_score,
            "face_match_status": match_status,
        }

    application = DriverApplication(
        user_id=current_user.id,
        vehicle_type=request.vehicle_type.lower(),
        vehicle_number=request.vehicle_number.upper().strip(),
        license_number=request.license_number.upper().strip(),
        document_url=request.document_url,
        aadhaar_number=request.aadhaar_number,
        aadhaar_url=request.aadhaar_url,
        selfie_url=request.selfie_url,
        face_similarity_score=similarity_score,
        face_match_status=match_status,
        status="pending",
    )
    session.add(application)
    session.commit()
    session.refresh(application)

    # Also log verification record for admin review queue
    v_record = session.exec(
        select(VerificationRecord).where(VerificationRecord.user_id == current_user.id)
    ).first()

    if not v_record:
        v_record = VerificationRecord(
            user_id=current_user.id,
            document_type="driving_license",
            document_url=request.document_url or "",
            selfie_url=request.selfie_url,
            face_score=similarity_score / 100.0,
            document_score=0.95,
            signal_score=1.0,
            composite_score=round(0.5 * (similarity_score / 100.0) + 0.3 * 0.95 + 0.2 * 1.0, 3),
            status="manual_review",
            review_notes=f"AWS Rekognition CompareFaces similarity: {similarity_score}%. Awaiting authorized admin sign-off.",
        )
        session.add(v_record)
        session.commit()

    return {
        "message": "Driver application submitted successfully for review.",
        "application_id": application.id,
        "status": application.status,
        "face_similarity_score": similarity_score,
        "face_match_status": match_status,
    }


@router.get("/me")
def get_driver_profile(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    application = session.exec(
        select(DriverApplication).where(DriverApplication.user_id == current_user.id)
    ).first()

    driver = session.exec(
        select(Driver).where(Driver.user_id == current_user.id)
    ).first()

    return {
        "user_id": current_user.id,
        "full_name": current_user.full_name,
        "application": {
            "id": application.id if application else None,
            "status": application.status if application else "none",
            "vehicle_type": application.vehicle_type if application else None,
            "vehicle_number": application.vehicle_number if application else None,
            "license_number": application.license_number if application else None,
            "aadhaar_number": application.aadhaar_number if application else None,
            "face_similarity_score": application.face_similarity_score if application else None,
            "face_match_status": application.face_match_status if application else None,
            "rejection_reason": application.rejection_reason if application else None,
            "created_at": application.created_at if application else None,
        } if application else None,
        "driver": {
            "id": driver.id,
            "approved": driver.approved,
            "is_online": driver.is_online,
            "vehicle_type": driver.vehicle_type,
            "vehicle_number": driver.vehicle_number,
            "rating_average": driver.rating_average,
            "total_rides": driver.total_rides,
            "current_latitude": driver.current_latitude,
            "current_longitude": driver.current_longitude,
        } if driver else None,
    }


@router.post("/toggle-online")
def toggle_online(
    request: ToggleOnlineRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    driver = session.exec(
        select(Driver).where(Driver.user_id == current_user.id)
    ).first()

    if not driver:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver account not found. Please apply first.",
        )

    if not driver.approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver application is pending or rejected. Only approved drivers can go online.",
        )

    driver.is_online = request.is_online
    if request.latitude and request.longitude:
        driver.current_latitude = request.latitude
        driver.current_longitude = request.longitude
        driver.last_location_update = datetime.now(timezone.utc)

    session.add(driver)
    session.commit()
    session.refresh(driver)

    return {
        "message": f"Driver is now {'ONLINE' if driver.is_online else 'OFFLINE'}.",
        "is_online": driver.is_online,
        "current_latitude": driver.current_latitude,
        "current_longitude": driver.current_longitude,
    }


@router.get("/applications")
def list_applications(
    status_filter: Optional[str] = None,
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    query = select(DriverApplication)
    if status_filter:
        query = query.where(DriverApplication.status == status_filter.lower())

    apps = session.exec(query).all()
    results = []
    for app in apps:
        applicant = session.get(User, app.user_id)
        results.append({
            "id": app.id,
            "user_id": app.user_id,
            "applicant_name": applicant.full_name if applicant else "Unknown",
            "applicant_email": applicant.email if applicant else "Unknown",
            "applicant_phone": applicant.phone if applicant else "Unknown",
            "vehicle_type": app.vehicle_type,
            "vehicle_number": app.vehicle_number,
            "license_number": app.license_number,
            "document_url": app.document_url,
            "aadhaar_number": app.aadhaar_number,
            "aadhaar_url": app.aadhaar_url,
            "selfie_url": app.selfie_url,
            "face_similarity_score": app.face_similarity_score,
            "face_match_status": app.face_match_status,
            "status": app.status,
            "rejection_reason": app.rejection_reason,
            "created_at": app.created_at,
            "reviewed_at": app.reviewed_at,
        })
    return results


@router.post("/applications/{application_id}/review")
def review_application(
    application_id: int,
    review: ReviewApplicationRequest,
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    app = session.get(DriverApplication, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    new_status = review.status.lower().strip()
    if new_status not in ["approved", "rejected"]:
        raise HTTPException(status_code=400, detail="Status must be 'approved' or 'rejected'")

    app.status = new_status
    app.reviewed_at = datetime.now(timezone.utc)
    if new_status == "rejected":
        app.rejection_reason = review.rejection_reason or "Documents did not meet safety guidelines."
    else:
        app.rejection_reason = None

        # Promote user role to driver
        user = session.get(User, app.user_id)
        if user:
            user.role = "driver"
            session.add(user)

        # Create or update Driver record
        driver = session.exec(select(Driver).where(Driver.user_id == app.user_id)).first()
        if not driver:
            driver = Driver(
                user_id=app.user_id,
                vehicle_type=app.vehicle_type,
                vehicle_number=app.vehicle_number,
                approved=True,
                is_online=False,
            )
            session.add(driver)
            session.commit()
            session.refresh(driver)
        else:
            driver.approved = True
            driver.vehicle_type = app.vehicle_type
            driver.vehicle_number = app.vehicle_number
            session.add(driver)
            session.commit()
            session.refresh(driver)

        # Upsert Vehicle record idempotently
        vehicle = session.exec(select(Vehicle).where(Vehicle.driver_id == driver.id)).first()
        if not vehicle:
            vehicle = session.exec(select(Vehicle).where(Vehicle.registration_number == app.vehicle_number)).first()

        if not vehicle:
            vehicle = Vehicle(
                driver_id=driver.id,
                vehicle_type=app.vehicle_type,
                registration_number=app.vehicle_number,
                model="Standard Approved",
                color="Pink & Teal",
            )
            session.add(vehicle)
        else:
            vehicle.driver_id = driver.id
            vehicle.vehicle_type = app.vehicle_type
            vehicle.registration_number = app.vehicle_number
            session.add(vehicle)

    # Log audit
    audit = AuditLog(
        user_id=admin.id,
        action=f"DRIVER_APPLICATION_{new_status.upper()}",
        target_type="DriverApplication",
        target_id=str(app.id),
        details_json=f'{{"applicant_id": {app.user_id}, "status": "{new_status}"}}',
    )
    session.add(audit)
    session.add(app)
    session.commit()

    return {
        "message": f"Driver application has been {new_status}.",
        "application_id": app.id,
        "status": app.status,
        "reviewed_at": app.reviewed_at,
    }
