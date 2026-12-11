from datetime import datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlmodel import Session, select, func

from database import get_session
from models import (
    AuditLog, CommunityPost, Driver, DriverApplication, EmergencyEvent,
    Payment, PlatformSettings, Ride, TripGuardianEvent, User, VerificationRecord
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


# --------------------------------------------------------------------------- #
# Platform settings (the console's Settings tab)                               #
# --------------------------------------------------------------------------- #

GUARDIAN_CHECKIN_THRESHOLD = 0.40
GUARDIAN_CRITICAL_THRESHOLD = 0.70


class UpdatePlatformSettingsRequest(BaseModel):
    trip_guardian_enabled: Optional[bool] = None


def get_platform_settings(session: Session) -> PlatformSettings:
    """Return the single settings row, creating it with safe defaults if absent."""
    settings = session.get(PlatformSettings, 1)
    if settings is None:
        settings = PlatformSettings(id=1, trip_guardian_enabled=True)
        session.add(settings)
        session.commit()
        session.refresh(settings)
    return settings


def _settings_row(settings: PlatformSettings) -> dict:
    return {
        "trip_guardian_enabled": bool(settings.trip_guardian_enabled),
        "updated_at": settings.updated_at.isoformat() if settings.updated_at else None,
        "guardian_thresholds": {
            "checkin": GUARDIAN_CHECKIN_THRESHOLD,
            "critical": GUARDIAN_CRITICAL_THRESHOLD,
        },
    }


@router.get("/settings")
def read_platform_settings(
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    return _settings_row(get_platform_settings(session))


@router.patch("/settings")
def update_platform_settings(
    request: UpdatePlatformSettingsRequest,
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    """Toggle platform-wide safety behaviour from the admin console."""
    settings = get_platform_settings(session)
    if request.trip_guardian_enabled is not None:
        settings.trip_guardian_enabled = request.trip_guardian_enabled
    settings.updated_at = datetime.now(timezone.utc)
    session.add(settings)
    session.commit()
    session.refresh(settings)
    return _settings_row(settings)


# --------------------------------------------------------------------------- #
# Analytics feeds                                                              #
# --------------------------------------------------------------------------- #


@router.get("/ride_per_day")
def get_rides_per_day(
    days: int = 7,
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    """Daily ride volume for the last ``days`` days, oldest first (zero-filled)."""
    days = max(1, min(days, 30))
    today = datetime.now(timezone.utc).date()
    start_day = today - timedelta(days=days - 1)

    buckets = {}
    for offset in range(days):
        key = (start_day + timedelta(days=offset)).isoformat()
        buckets[key] = {"date": key, "rides": 0, "completed": 0, "cancelled": 0}

    for ride in session.exec(select(Ride)).all():
        if not ride.created_at:
            continue
        created = ride.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        bucket = buckets.get(created.date().isoformat())
        if bucket is None:
            continue
        bucket["rides"] += 1
        if ride.status == "COMPLETED":
            bucket["completed"] += 1
        elif ride.status == "CANCELLED":
            bucket["cancelled"] += 1

    return [buckets[(start_day + timedelta(days=o)).isoformat()] for o in range(days)]


@router.get("/active_drivers")
def list_active_drivers(
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    drivers = session.exec(
        select(Driver).where(Driver.approved == True, Driver.is_online == True)
    ).all()

    rows = []
    for driver in drivers:
        user = session.get(User, driver.user_id)
        rows.append({
            "driver_id": driver.id,
            "full_name": user.full_name if user else "Driver",
            "phone": user.phone if user else None,
            "vehicle_type": driver.vehicle_type,
            "vehicle_number": driver.vehicle_number,
            "latitude": driver.current_latitude,
            "longitude": driver.current_longitude,
            "rating_average": driver.rating_average,
            "total_rides": driver.total_rides,
            "is_online": driver.is_online,
        })
    return rows


@router.get("/safety_alerts")
def list_safety_alerts(
    limit: int = 25,
    admin: User = Depends(require_role(["admin"])),
    session: Session = Depends(get_session),
):
    """Recent SOS triggers and critical Trip Guardian anomalies, newest first."""
    limit = max(1, min(limit, 100))
    alerts = []

    for event in session.exec(
        select(EmergencyEvent).order_by(EmergencyEvent.created_at.desc()).limit(limit)
    ).all():
        created = getattr(event, "created_at", None)
        alerts.append({
            "kind": "SOS",
            "id": event.id,
            "ride_id": event.ride_id,
            "status": event.status,
            "event_type": event.event_type,
            "notes": getattr(event, "notes", None),
            "created_at": created.isoformat() if created else None,
        })

    for guardian in session.exec(
        select(TripGuardianEvent)
        .where(TripGuardianEvent.event_type == "CRITICAL_ANOMALY")
        .order_by(TripGuardianEvent.created_at.desc())
        .limit(limit)
    ).all():
        alerts.append({
            "kind": "GUARDIAN",
            "id": guardian.id,
            "ride_id": guardian.ride_id,
            "status": guardian.user_response,
            "event_type": guardian.event_type,
            "score": guardian.monitoring_score,
            "created_at": guardian.created_at.isoformat() if guardian.created_at else None,
        })

    alerts.sort(key=lambda alert: alert["created_at"] or "", reverse=True)
    return alerts[:limit]
