from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlmodel import Session, select, func

from database import get_session
from models import (
    AuditLog, CommunityPost, Driver, DriverApplication, EmergencyEvent,
    Payment, Ride, TripGuardianEvent, User, VerificationRecord
)
from realtime_manager import realtime_manager
from security import DESIGNATED_ADMIN_EMAIL, get_current_user, require_role

router = APIRouter(prefix="/api/v1/admin", tags=["Administrator Dashboard & Analytics"])


@router.get("/metrics")
def get_dashboard_metrics(
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    # 1. User & Driver Counts
    total_users = len(session.exec(select(User)).all())
    total_riders = len(session.exec(select(User).where(User.role == "rider")).all())
    total_drivers = len(session.exec(select(Driver)).all())
    active_online_drivers = len(session.exec(select(Driver).where(Driver.is_online == True, Driver.approved == True)).all())
    pending_applications = len(session.exec(select(DriverApplication).where(DriverApplication.status == "pending")).all())
    pending_verifications = len(session.exec(select(VerificationRecord).where(VerificationRecord.status.in_(["pending", "manual_review"]))).all())

    # 2. Ride Counts
    all_rides = session.exec(select(Ride)).all()
    total_rides = len(all_rides)
    active_rides = len([r for r in all_rides if r.status in ["REQUESTED", "DRIVER_ASSIGNED", "DRIVER_ARRIVING", "DRIVER_ARRIVED", "OTP_VERIFIED", "IN_PROGRESS"]])
    completed_rides = len([r for r in all_rides if r.status == "COMPLETED"])
    cancelled_rides = len([r for r in all_rides if r.status == "CANCELLED"])
    accepted_rides = len([r for r in all_rides if r.driver_id is not None])

    # 3. Safety & Emergency Counts
    emergency_events_count = len(session.exec(select(EmergencyEvent)).all())
    active_sos_alerts = len(session.exec(select(EmergencyEvent).where(EmergencyEvent.status == "TRIGGERED")).all())
    guardian_events_count = len(session.exec(select(TripGuardianEvent)).all())
    reported_posts_count = len(session.exec(select(CommunityPost).where(CommunityPost.is_reported == True)).all())

    # 4. Performance Formulas

    # A. Ride Completion Rate:
    # Completion Rate = (Completed Rides / Eligible Accepted Rides) * 100
    if accepted_rides > 0:
        completion_rate = round((completed_rides / accepted_rides) * 100.0, 2)
        completion_rate_display = f"{completion_rate}%"
    else:
        completion_rate = None
        completion_rate_display = "Not enough data (no accepted rides yet)"

    # B. Synchronization efficiency: S = (Ns / Nt) * 100
    # C. Average response time: Tavg = (1/N) * sum(Ti)
    realtime_stats = realtime_manager.get_metrics()
    nt = realtime_stats["total_events_generated"]
    ns = realtime_stats["successfully_synced_events"]
    n_ops = realtime_stats["measured_operations_count"]

    if nt > 0:
        sync_efficiency = realtime_stats["sync_efficiency_percentage"]
        sync_efficiency_display = f"{sync_efficiency}% ({ns}/{nt} synced)"
    else:
        sync_efficiency = 100.0
        sync_efficiency_display = "100% (idle / baseline)"

    if n_ops > 0:
        avg_response_time_ms = realtime_stats["average_response_time_ms"]
        avg_response_time_display = f"{avg_response_time_ms} ms"
    else:
        avg_response_time_ms = None
        avg_response_time_display = "Not enough data (no operations measured yet)"

    # 5. Financial Summary
    all_payments = session.exec(select(Payment).where(Payment.status == "completed")).all()
    total_revenue = round(sum(p.amount for p in all_payments), 2)

    return {
        "user_metrics": {
            "total_users": total_users,
            "total_riders": total_riders,
            "total_drivers": total_drivers,
            "active_online_drivers": active_online_drivers,
            "pending_driver_applications": pending_applications,
            "pending_id_verifications": pending_verifications,
        },
        "ride_metrics": {
            "total_rides": total_rides,
            "active_rides": active_rides,
            "completed_rides": completed_rides,
            "cancelled_rides": cancelled_rides,
            "accepted_rides": accepted_rides,
        },
        "safety_metrics": {
            "total_emergency_events": emergency_events_count,
            "active_sos_alerts": active_sos_alerts,
            "trip_guardian_events": guardian_events_count,
            "reported_community_posts": reported_posts_count,
        },
        "performance_formulas": {
            "ride_completion_rate": {
                "formula": "Completion Rate = (Completed Rides / Eligible Accepted Rides) * 100",
                "completed": completed_rides,
                "accepted": accepted_rides,
                "value": completion_rate,
                "display": completion_rate_display,
            },
            "synchronization_efficiency": {
                "formula": "S = (Ns / Nt) * 100",
                "ns": ns,
                "nt": nt,
                "value": sync_efficiency,
                "display": sync_efficiency_display,
            },
            "average_response_time": {
                "formula": "Tavg = (1/N) * sum(Ti)",
                "measured_operations": n_ops,
                "value_ms": avg_response_time_ms,
                "display": avg_response_time_display,
            },
        },
        "financial_metrics": {
            "total_revenue_inr": total_revenue,
            "completed_transactions": len(all_payments),
        },
    }


@router.get("/active-rides")
def get_all_active_rides(
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    rides = session.exec(
        select(Ride)
        .where(Ride.status.in_(["REQUESTED", "DRIVER_ASSIGNED", "DRIVER_ARRIVING", "DRIVER_ARRIVED", "OTP_VERIFIED", "IN_PROGRESS"]))
        .order_by(Ride.created_at.desc())
    ).all()

    results = []
    for r in rides:
        rider = session.get(User, r.rider_id)
        driver_name = "Not assigned"
        if r.driver_id:
            driver = session.get(Driver, r.driver_id)
            if driver:
                du = session.get(User, driver.user_id)
                driver_name = du.full_name if du else "Driver"

        results.append({
            "id": r.id,
            "rider_name": rider.full_name if rider else "Rider",
            "driver_name": driver_name,
            "pickup": r.pickup_address,
            "destination": r.destination_address,
            "vehicle_type": r.vehicle_type,
            "status": r.status,
            "estimated_fare": r.estimated_fare,
            "created_at": r.created_at,
        })
    return results


class UpdateUserRequest(BaseModel):
    is_active: Optional[bool] = None
    role: Optional[str] = None
    is_verified: Optional[bool] = None


def _user_row(user: User) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "is_verified": bool(user.is_verified),
        "is_active": bool(getattr(user, "is_active", True)),
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.get("/users")
def list_users(
    role: Optional[str] = None,
    limit: int = 200,
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    """Member directory behind the console's user-management table."""
    limit = max(1, min(limit, 500))
    statement = select(User).order_by(User.created_at.desc()).limit(limit)
    if role:
        statement = (
            select(User).where(User.role == role).order_by(User.created_at.desc()).limit(limit)
        )
    return [_user_row(u) for u in session.exec(statement).all()]


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    request: UpdateUserRequest,
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    """Enable/disable a member or change their role.

    Disabling is a real kill-switch: the account can no longer sign in and any
    live token is refused, and a driver is forced offline so she stops receiving
    ride requests.
    """
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if request.role is not None and request.role not in ("rider", "driver", "admin"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role must be one of: rider, driver, admin",
        )

    disabling = request.is_active is False
    if disabling:
        is_designated_admin = (
            (user.email or "").lower().strip() == DESIGNATED_ADMIN_EMAIL
        )
        if user.id == admin.id or is_designated_admin:
            # Locking out the designated admin would take the whole console down.
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The designated admin account cannot be disabled",
            )

    if request.is_active is not None:
        user.is_active = request.is_active
        if request.is_active is False:
            driver = session.exec(select(Driver).where(Driver.user_id == user.id)).first()
            if driver:
                driver.is_online = False
                session.add(driver)
    if request.role is not None:
        user.role = request.role
    if request.is_verified is not None:
        user.is_verified = request.is_verified

    session.add(user)
    session.commit()
    session.refresh(user)
    return _user_row(user)


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = 50,
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    logs = session.exec(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    ).all()
    return logs
