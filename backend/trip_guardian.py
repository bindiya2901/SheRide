from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from database import get_session
from models import EmergencyEvent, PlatformSettings, Ride, TripGuardianEvent, User
from realtime_manager import realtime_manager
from security import get_current_user

router = APIRouter(prefix="/api/v1/safety/trip-guardian", tags=["Trip Guardian"])

# Configurable weights: wd + ws + wt = 1.0
WEIGHT_ROUTE_DEV = 0.5
WEIGHT_STOP_DURATION = 0.3
WEIGHT_EXCESS_DURATION = 0.2


class EvaluateMonitoringRequest(BaseModel):
    ride_id: int
    route_deviation_km: float = Field(default=0.0)
    stop_duration_seconds: int = Field(default=0)
    excess_duration_seconds: int = Field(default=0)


class RespondCheckinRequest(BaseModel):
    response: str = Field(description="'IM_SAFE' or 'NEED_HELP'")


def score_monitoring(
    route_deviation_km: float,
    stop_duration_seconds: int,
    excess_duration_seconds: int,
) -> dict:
    """R = wd*Dn + ws*Sn + wt*Tn with each signal normalized to 0..1.

    Shared by the explicit ``/evaluate`` endpoint and the live location feed so a
    trip cannot score differently depending on who triggered the check.
    """
    dn = min(max(route_deviation_km / 2.0, 0.0), 1.0)
    sn = min(max(stop_duration_seconds / 600.0, 0.0), 1.0)
    tn = min(max(excess_duration_seconds / 900.0, 0.0), 1.0)

    r_score = round(
        (WEIGHT_ROUTE_DEV * dn) + (WEIGHT_STOP_DURATION * sn) + (WEIGHT_EXCESS_DURATION * tn),
        3,
    )

    # Prototype heuristic: not a predictive safety model, accounts for normal stops
    event_type = "NORMAL_MONITORING"
    checkin_required = False
    if r_score >= 0.70:
        event_type = "CRITICAL_ANOMALY"
        checkin_required = True
    elif r_score >= 0.40:
        event_type = "CHECKIN_REQUIRED"
        checkin_required = True

    return {
        "monitoring_score": r_score,
        "normalized_deviation": round(dn, 3),
        "normalized_stop": round(sn, 3),
        "normalized_duration": round(tn, 3),
        "event_type": event_type,
        "checkin_required": checkin_required,
    }


def guardian_checkins_enabled(session: Session) -> bool:
    """Trip Guardian check-ins are on unless an admin turns the switch off."""
    settings = session.get(PlatformSettings, 1)
    return True if settings is None else bool(settings.trip_guardian_enabled)


def record_guardian_event(
    session: Session,
    ride: Ride,
    *,
    route_deviation_km: float,
    stop_duration_seconds: int,
    excess_duration_seconds: int,
) -> TripGuardianEvent:
    """Score the trip and persist the guardian observation."""
    scored = score_monitoring(route_deviation_km, stop_duration_seconds, excess_duration_seconds)
    event = TripGuardianEvent(
        ride_id=ride.id,
        monitoring_score=scored["monitoring_score"],
        route_deviation_km=route_deviation_km,
        normalized_deviation=scored["normalized_deviation"],
        stop_duration_seconds=stop_duration_seconds,
        normalized_stop=scored["normalized_stop"],
        excess_duration_seconds=excess_duration_seconds,
        normalized_duration=scored["normalized_duration"],
        event_type=scored["event_type"],
        user_response="PENDING" if scored["checkin_required"] else "NOT_NEEDED",
    )
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


@router.post("/evaluate")
async def evaluate_trip_safety(
    request: EvaluateMonitoringRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    ride = session.get(Ride, request.ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found")

    if not guardian_checkins_enabled(session):
        scored = score_monitoring(
            request.route_deviation_km,
            request.stop_duration_seconds,
            request.excess_duration_seconds,
        )
        return {
            "event_id": None,
            "monitoring_score": scored["monitoring_score"],
            "normalized_deviation": scored["normalized_deviation"],
            "normalized_stop": scored["normalized_stop"],
            "normalized_duration": scored["normalized_duration"],
            "event_type": "GUARDIAN_DISABLED",
            "checkin_required": False,
            "guardian_enabled": False,
            "weights": {"wd": WEIGHT_ROUTE_DEV, "ws": WEIGHT_STOP_DURATION, "wt": WEIGHT_EXCESS_DURATION},
            "disclaimer": "Trip Guardian check-ins are switched off in the admin console.",
        }

    event = record_guardian_event(
        session,
        ride,
        route_deviation_km=request.route_deviation_km,
        stop_duration_seconds=request.stop_duration_seconds,
        excess_duration_seconds=request.excess_duration_seconds,
    )
    r_score = event.monitoring_score
    dn = event.normalized_deviation
    sn = event.normalized_stop
    tn = event.normalized_duration
    event_type = event.event_type
    checkin_required = event.user_response == "PENDING"

    if checkin_required:
        await realtime_manager.broadcast_to_ride(
            ride_id=ride.id,
            event_type="TRIP_GUARDIAN_ALERT",
            data={
                "event_id": event.id,
                "score": r_score,
                "event_type": event_type,
                "message": "Trip Guardian detected route deviation or unexpected stop. Please confirm you are safe.",
                "weights": {"wd": WEIGHT_ROUTE_DEV, "ws": WEIGHT_STOP_DURATION, "wt": WEIGHT_EXCESS_DURATION},
            },
        )

    return {
        "event_id": event.id,
        "monitoring_score": r_score,
        "normalized_deviation": dn,
        "normalized_stop": sn,
        "normalized_duration": tn,
        "event_type": event_type,
        "checkin_required": checkin_required,
        "guardian_enabled": True,
        "weights": {"wd": WEIGHT_ROUTE_DEV, "ws": WEIGHT_STOP_DURATION, "wt": WEIGHT_EXCESS_DURATION},
        "disclaimer": "This is a prototype heuristic for demonstration and assistance, not a validated legal/medical predictive safety model.",
    }


@router.post("/{event_id}/respond")
async def respond_to_checkin(
    event_id: int,
    request: RespondCheckinRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    event = session.get(TripGuardianEvent, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Guardian event not found")

    ride = session.get(Ride, event.ride_id)
    if not ride or (ride.rider_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=403, detail="Unauthorized")

    resp = request.response.upper().strip()
    if resp not in ["IM_SAFE", "NEED_HELP"]:
        raise HTTPException(status_code=400, detail="Response must be 'IM_SAFE' or 'NEED_HELP'")

    event.user_response = resp
    event.responded_at = datetime.now(timezone.utc)
    session.add(event)

    if resp == "NEED_HELP":
        # Automatically trigger an emergency event
        sos = EmergencyEvent(
            user_id=current_user.id,
            ride_id=ride.id,
            latitude=ride.pickup_latitude,
            longitude=ride.pickup_longitude,
            event_type="TRIP_GUARDIAN_ESCALATION",
            status="TRIGGERED",
            delivery_status="SIMULATED_TEST_MODE",
            notes="Escalated automatically via Trip Guardian 'NEED HELP' response.",
        )
        session.add(sos)

    session.commit()

    await realtime_manager.broadcast_to_ride(
        ride_id=ride.id,
        event_type="TRIP_GUARDIAN_RESOLVED",
        data={"event_id": event.id, "response": resp},
    )

    return {
        "message": f"Response '{resp}' registered successfully.",
        "event_id": event.id,
        "user_response": event.user_response,
        "responded_at": event.responded_at,
    }


@router.get("/{ride_id}/history")
def get_trip_guardian_history(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    events = session.exec(
        select(TripGuardianEvent)
        .where(TripGuardianEvent.ride_id == ride_id)
        .order_by(TripGuardianEvent.created_at.desc())
    ).all()

    return [
        {
            "id": e.id,
            "monitoring_score": e.monitoring_score,
            "route_deviation_km": e.route_deviation_km,
            "stop_duration_seconds": e.stop_duration_seconds,
            "excess_duration_seconds": e.excess_duration_seconds,
            "event_type": e.event_type,
            "user_response": e.user_response,
            "created_at": e.created_at,
            "responded_at": e.responded_at,
        }
        for e in events
    ]
