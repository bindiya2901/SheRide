import math
import random
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from database import get_session
from models import (
    Driver, FareConfiguration, Payment, Ride, RideLocation, RideOTP,
    RideStatusHistory, User, Vehicle
)
from realtime_manager import realtime_manager
from security import get_current_user

router = APIRouter(prefix="/api/v1/rides", tags=["Rides"])


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    # Convert latitude and longitude to radians
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return 6371.0 * c


def calculate_authoritative_fare(
    session: Session,
    vehicle_type: str,
    distance_km: float,
    duration_minutes: float,
) -> float:
    fare_cfg = session.exec(
        select(FareConfiguration).where(
            FareConfiguration.vehicle_type == vehicle_type.lower(),
            FareConfiguration.is_active == True,
        )
    ).first()

    if not fare_cfg:
        # Fallback default configuration
        base = 20.0
        per_km = 10.0
        per_min = 1.0
        surge = 1.0
        min_fare = 30.0
    else:
        base = fare_cfg.base_fare
        per_km = fare_cfg.rate_per_km
        per_min = fare_cfg.rate_per_minute
        surge = fare_cfg.surge_multiplier
        min_fare = fare_cfg.minimum_fare

    # Estimated Fare = Base + (km * Rate/km) + (min * Rate/min) + Additional Fees
    raw_estimate = base + (distance_km * per_km) + (duration_minutes * per_min)
    final_fare = max(raw_estimate * surge, min_fare)
    return round(final_fare, 2)


# ==========================================
# Pydantic Request Schemas
# ==========================================

class FareEstimateRequest(BaseModel):
    vehicle_type: str
    pickup_latitude: float
    pickup_longitude: float
    destination_latitude: float
    destination_longitude: float


class CreateRideRequest(BaseModel):
    pickup_address: str
    destination_address: str
    pickup_latitude: float
    pickup_longitude: float
    destination_latitude: float
    destination_longitude: float
    vehicle_type: str
    estimated_distance_km: Optional[float] = None
    estimated_duration_mins: Optional[float] = None
    selected_route_preference: Optional[str] = "safe_short"  # safe, short, safe_short
    selected_route_polyline: Optional[str] = None


class RouteChangeRequest(BaseModel):
    new_route_polyline: Optional[str] = None
    reason: str = Field(description="e.g. road_closure, construction, passenger_request")
    estimated_extra_km: Optional[float] = 0.0


class RouteChangeApprovalRequest(BaseModel):
    approved: bool
    notes: Optional[str] = None


class VerifyOTPRequest(BaseModel):
    otp_code: str


class LocationUpdateRequest(BaseModel):
    latitude: float
    longitude: float
    speed: Optional[float] = 0.0
    heading: Optional[float] = 0.0
    accuracy: Optional[float] = 5.0


class CancelRideRequest(BaseModel):
    reason: Optional[str] = "Cancelled by user"


# ==========================================
# Endpoints
# ==========================================

@router.post("/estimate-fare")
def estimate_fare(
    request: FareEstimateRequest,
    session: Session = Depends(get_session),
):
    dist_km = haversine_distance_km(
        request.pickup_latitude, request.pickup_longitude,
        request.destination_latitude, request.destination_longitude
    )
    # Estimate average speed 25 km/h in city
    duration_mins = max((dist_km / 25.0) * 60.0, 5.0)

    fare = calculate_authoritative_fare(
        session, request.vehicle_type, dist_km, duration_mins
    )

    return {
        "vehicle_type": request.vehicle_type,
        "estimated_distance_km": round(dist_km, 2),
        "estimated_duration_mins": round(duration_mins, 1),
        "estimated_fare": fare,
        "currency": "INR",
    }


@router.post("/", status_code=status.HTTP_201_CREATED)
async def request_ride(
    request: CreateRideRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    # Calculate backend authoritative distance, duration & fare
    dist_km = haversine_distance_km(
        request.pickup_latitude, request.pickup_longitude,
        request.destination_latitude, request.destination_longitude
    )
    duration_mins = (dist_km / 25.0) * 60.0
    if request.estimated_duration_mins and request.estimated_duration_mins > 0:
        duration_mins = request.estimated_duration_mins

    fare = calculate_authoritative_fare(
        session, request.vehicle_type, dist_km, duration_mins
    )

    ride = Ride(
        rider_id=current_user.id,
        pickup_address=request.pickup_address,
        destination_address=request.destination_address,
        pickup_latitude=request.pickup_latitude,
        pickup_longitude=request.pickup_longitude,
        destination_latitude=request.destination_latitude,
        destination_longitude=request.destination_longitude,
        vehicle_type=request.vehicle_type.lower(),
        estimated_distance_km=round(dist_km, 2),
        estimated_duration_mins=round(duration_mins, 1),
        estimated_fare=fare,
        selected_route_preference=request.selected_route_preference or "safe_short",
        selected_route_polyline=request.selected_route_polyline,
        driver_deviation_detected=False,
        route_change_approved_by_rider=True,
        status="REQUESTED",
    )
    session.add(ride)
    session.commit()
    session.refresh(ride)

    # Initial history
    history = RideStatusHistory(
        ride_id=ride.id,
        old_status=None,
        new_status="REQUESTED",
        notes="Ride created by rider",
    )
    session.add(history)
    session.commit()

    return {
        "message": "Ride request created successfully.",
        "ride_id": ride.id,
        "status": ride.status,
        "estimated_fare": ride.estimated_fare,
        "estimated_distance_km": ride.estimated_distance_km,
        "estimated_duration_mins": ride.estimated_duration_mins,
    }


@router.get("/available")
def get_available_rides(
    max_distance_km: float = Query(default=15.0),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    # Only approved and online drivers can see available requests
    driver = session.exec(select(Driver).where(Driver.user_id == current_user.id)).first()
    if not driver or not driver.approved or not driver.is_online:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver must be approved and currently online to view ride requests.",
        )

    # Find requested rides matching vehicle type
    rides = session.exec(
        select(Ride).where(
            Ride.status == "REQUESTED",
            Ride.driver_id == None,
            Ride.vehicle_type == driver.vehicle_type,
        )
    ).all()

    eligible = []
    d_lat = driver.current_latitude or 12.9716
    d_lon = driver.current_longitude or 77.5946

    for r in rides:
        pickup_dist = haversine_distance_km(d_lat, d_lon, r.pickup_latitude, r.pickup_longitude)
        if pickup_dist <= max_distance_km:
            rider = session.get(User, r.rider_id)
            eligible.append({
                "ride_id": r.id,
                "rider_name": rider.full_name if rider else "Rider",
                "pickup_address": r.pickup_address,
                "destination_address": r.destination_address,
                "pickup_latitude": r.pickup_latitude,
                "pickup_longitude": r.pickup_longitude,
                "destination_latitude": r.destination_latitude,
                "destination_longitude": r.destination_longitude,
                "vehicle_type": r.vehicle_type,
                "estimated_fare": r.estimated_fare,
                "distance_to_pickup_km": round(pickup_dist, 2),
                "created_at": r.created_at,
            })

    return eligible


@router.post("/{ride_id}/accept")
async def accept_ride(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    # 1. Verify driver
    driver = session.exec(
        select(Driver).where(Driver.user_id == current_user.id)
    ).first()

    if not driver or not driver.approved or not driver.is_online:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only approved, online drivers can accept rides.",
        )

    # 2. Atomic selection with FOR UPDATE lock to prevent race conditions
    ride = session.exec(
        select(Ride).where(Ride.id == ride_id).with_for_update()
    ).first()

    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found.")

    if ride.status != "REQUESTED" or ride.driver_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ride has already been accepted by another driver or is no longer available.",
        )

    # 3. Assign driver and transition state
    ride.driver_id = driver.id
    ride.status = "DRIVER_ASSIGNED"
    ride.updated_at = datetime.now(timezone.utc)

    # 4. Generate secure 4-digit ride OTP
    otp_code = f"{random.randint(1000, 9999)}"
    otp_record = session.exec(select(RideOTP).where(RideOTP.ride_id == ride.id)).first()
    if not otp_record:
        otp_record = RideOTP(
            ride_id=ride.id,
            otp_code=otp_code,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        session.add(otp_record)
    else:
        otp_record.otp_code = otp_code
        otp_record.verified = False
        otp_record.expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        session.add(otp_record)

    history = RideStatusHistory(
        ride_id=ride.id,
        old_status="REQUESTED",
        new_status="DRIVER_ASSIGNED",
        notes=f"Accepted by driver {driver.id}",
    )
    session.add(history)
    session.add(ride)
    session.commit()
    session.refresh(ride)

    # 5. Broadcast real-time update
    driver_user = session.get(User, driver.user_id)
    await realtime_manager.broadcast_to_ride(
        ride_id=ride.id,
        event_type="DRIVER_ASSIGNED",
        data={
            "status": "DRIVER_ASSIGNED",
            "driver_id": driver.id,
            "driver_name": driver_user.full_name if driver_user else "Driver",
            "vehicle_number": driver.vehicle_number,
            "vehicle_type": driver.vehicle_type,
            "rating": driver.rating_average,
        },
    )

    return {
        "message": "Ride accepted successfully.",
        "ride_id": ride.id,
        "status": ride.status,
        "driver_id": driver.id,
    }


@router.post("/{ride_id}/arrived")
async def driver_arrived(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    ride = session.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found.")

    driver = session.exec(select(Driver).where(Driver.user_id == current_user.id)).first()
    if not driver or ride.driver_id != driver.id:
        raise HTTPException(status_code=403, detail="Unauthorized.")

    ride.status = "DRIVER_ARRIVED"
    ride.updated_at = datetime.now(timezone.utc)

    history = RideStatusHistory(
        ride_id=ride.id,
        old_status="DRIVER_ASSIGNED",
        new_status="DRIVER_ARRIVED",
        notes="Driver marked arrived at pickup point",
    )
    session.add(history)
    session.add(ride)
    session.commit()

    await realtime_manager.broadcast_to_ride(
        ride_id=ride.id,
        event_type="DRIVER_ARRIVED",
        data={"status": "DRIVER_ARRIVED", "message": "Driver has arrived at the pickup location."},
    )

    return {"message": "Arrival confirmed.", "status": ride.status}


@router.post("/{ride_id}/verify-otp")
async def verify_ride_otp(
    ride_id: int,
    request: VerifyOTPRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    ride = session.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found.")

    driver = session.exec(select(Driver).where(Driver.user_id == current_user.id)).first()
    if not driver or ride.driver_id != driver.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned driver can verify the ride OTP.",
        )

    if ride.status not in ("DRIVER_ASSIGNED", "DRIVER_ARRIVED"):
        raise HTTPException(
            status_code=400,
            detail=f"Ride OTP cannot be verified while the ride is {ride.status}.",
        )

    otp_rec = session.exec(select(RideOTP).where(RideOTP.ride_id == ride.id)).first()
    if not otp_rec:
        raise HTTPException(status_code=404, detail="OTP record not found for this ride.")

    if otp_rec.verified:
        raise HTTPException(status_code=400, detail="OTP already verified.")

    expires_at = otp_rec.expires_at
    if expires_at is not None:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < datetime.now(timezone.utc):
            raise HTTPException(
                status_code=400,
                detail="Ride OTP has expired. Ask the rider for a fresh PIN.",
            )

    if otp_rec.otp_code != request.otp_code.strip():
        otp_rec.attempts += 1
        session.add(otp_rec)
        session.commit()
        raise HTTPException(status_code=400, detail="Invalid OTP code. Please ask rider for the 4-digit PIN.")

    # Success: verify OTP and transition trip to IN_PROGRESS
    otp_rec.verified = True
    session.add(otp_rec)

    ride.status = "IN_PROGRESS"
    ride.started_at = datetime.now(timezone.utc)
    ride.updated_at = datetime.now(timezone.utc)

    history = RideStatusHistory(
        ride_id=ride.id,
        old_status="DRIVER_ARRIVED",
        new_status="IN_PROGRESS",
        notes="OTP verified by driver. Trip started.",
    )
    session.add(history)
    session.add(ride)
    session.commit()

    await realtime_manager.broadcast_to_ride(
        ride_id=ride.id,
        event_type="TRIP_STARTED",
        data={"status": "IN_PROGRESS", "started_at": ride.started_at.isoformat()},
    )

    return {"message": "OTP verified successfully. Trip is now IN_PROGRESS.", "status": ride.status}


@router.post("/{ride_id}/complete")
async def complete_ride(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    ride = session.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found.")

    driver = session.exec(select(Driver).where(Driver.user_id == current_user.id)).first()
    is_assigned_driver = driver is not None and ride.driver_id == driver.id
    if not (is_assigned_driver or current_user.role == "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned driver can complete this ride.",
        )

    if ride.status != "IN_PROGRESS":
        raise HTTPException(status_code=400, detail="Ride is not in progress.")

    ride.status = "COMPLETED"
    ride.completed_at = datetime.now(timezone.utc)
    ride.final_fare = ride.estimated_fare
    ride.updated_at = datetime.now(timezone.utc)

    # Update driver ride count
    if ride.driver_id:
        driver = session.get(Driver, ride.driver_id)
        if driver:
            driver.total_rides += 1
            session.add(driver)

    history = RideStatusHistory(
        ride_id=ride.id,
        old_status="IN_PROGRESS",
        new_status="COMPLETED",
        notes="Trip marked completed by driver. Ready for Razorpay payment.",
    )
    session.add(history)
    session.add(ride)
    session.commit()

    await realtime_manager.broadcast_to_ride(
        ride_id=ride.id,
        event_type="TRIP_COMPLETED",
        data={
            "status": "COMPLETED",
            "final_fare": ride.final_fare,
            "completed_at": ride.completed_at.isoformat(),
        },
    )

    return {
        "message": "Ride completed successfully. Proceed to Razorpay checkout.",
        "status": ride.status,
        "final_fare": ride.final_fare,
    }


@router.post("/{ride_id}/cancel")
async def cancel_ride(
    ride_id: int,
    request: CancelRideRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    ride = session.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found.")

    if ride.status in ["COMPLETED", "CANCELLED"]:
        raise HTTPException(status_code=400, detail="Ride is already finished or cancelled.")

    old_status = ride.status
    ride.status = "CANCELLED"
    ride.cancellation_reason = request.reason
    ride.updated_at = datetime.now(timezone.utc)

    history = RideStatusHistory(
        ride_id=ride.id,
        old_status=old_status,
        new_status="CANCELLED",
        notes=f"Cancelled by user {current_user.id}: {request.reason}",
    )
    session.add(history)
    session.add(ride)
    session.commit()

    await realtime_manager.broadcast_to_ride(
        ride_id=ride.id,
        event_type="TRIP_CANCELLED",
        data={"status": "CANCELLED", "reason": request.reason},
    )

    return {"message": "Ride cancelled.", "status": ride.status}


@router.post("/{ride_id}/location")
async def update_ride_location(
    ride_id: int,
    request: LocationUpdateRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    ride = session.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found.")

    driver = session.exec(select(Driver).where(Driver.user_id == current_user.id)).first()
    if not driver or ride.driver_id != driver.id:
        raise HTTPException(status_code=403, detail="Only assigned driver can post trip locations.")

    # 1. Update driver's current position
    driver.current_latitude = request.latitude
    driver.current_longitude = request.longitude
    driver.last_location_update = datetime.now(timezone.utc)
    session.add(driver)

    # 2. Record historical location
    location_rec = RideLocation(
        ride_id=ride.id,
        driver_id=driver.id,
        latitude=request.latitude,
        longitude=request.longitude,
        speed=request.speed or 0.0,
        heading=request.heading or 0.0,
        accuracy=request.accuracy or 5.0,
    )
    session.add(location_rec)
    session.commit()

    # 3. Check for route deviation when ride is IN_PROGRESS
    if ride.status == "IN_PROGRESS":
        direct_to_dest = haversine_distance_km(
            request.latitude, request.longitude,
            ride.destination_latitude, ride.destination_longitude
        )
        orig_direct = haversine_distance_km(
            ride.pickup_latitude, ride.pickup_longitude,
            ride.destination_latitude, ride.destination_longitude
        )
        if direct_to_dest > (orig_direct + 0.8) and not ride.driver_deviation_detected:
            ride.driver_deviation_detected = True
            session.add(ride)
            session.commit()
            await realtime_manager.broadcast_to_ride(
                ride_id=ride.id,
                event_type="ROUTE_DEVIATION",
                data={
                    "status": "ROUTE_DEVIATION_DETECTED",
                    "message": "Vehicle has deviated from rider-approved route.",
                    "driver_latitude": request.latitude,
                    "driver_longitude": request.longitude,
                },
            )

        # 3b. Feed Trip Guardian from the live trip: an off-route sample must
        # reach the rider as a check-in, not just a log line.
        try:
            from .trip_guardian import guardian_checkins_enabled, record_guardian_event, score_monitoring
            from .models import TripGuardianEvent
        except ImportError:
            from trip_guardian import guardian_checkins_enabled, record_guardian_event, score_monitoring
            from models import TripGuardianEvent

        pending = session.exec(
            select(TripGuardianEvent).where(
                TripGuardianEvent.ride_id == ride.id,
                TripGuardianEvent.user_response == "PENDING",
            )
        ).first()
        deviation_km = round(max(0.0, direct_to_dest - orig_direct), 3)
        excess_seconds = 0
        if ride.started_at and ride.estimated_duration_mins:
            started = ride.started_at
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            elapsed = (datetime.now(timezone.utc) - started).total_seconds()
            excess_seconds = int(max(0.0, elapsed - ride.estimated_duration_mins * 60))

        if pending is None and guardian_checkins_enabled(session):
            scored = score_monitoring(deviation_km, 0, excess_seconds)
            if scored["checkin_required"]:
                event = record_guardian_event(
                    session,
                    ride,
                    route_deviation_km=deviation_km,
                    stop_duration_seconds=0,
                    excess_duration_seconds=excess_seconds,
                )
                await realtime_manager.broadcast_to_ride(
                    ride_id=ride.id,
                    event_type="TRIP_GUARDIAN_ALERT",
                    data={
                        "event_id": event.id,
                        "score": event.monitoring_score,
                        "event_type": event.event_type,
                        "message": "Trip Guardian detected route deviation or unexpected stop. Please confirm you are safe.",
                    },
                )

    # 4. Broadcast to rider via WebSocket
    await realtime_manager.broadcast_to_ride(
        ride_id=ride.id,
        event_type="LOCATION_UPDATE",
        data={
            "latitude": request.latitude,
            "longitude": request.longitude,
            "speed": request.speed,
            "heading": request.heading,
            "deviation_detected": ride.driver_deviation_detected,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    return {"success": True, "latitude": request.latitude, "longitude": request.longitude}


@router.post("/{ride_id}/request-route-change")
async def request_route_change(
    ride_id: int,
    request: RouteChangeRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    ride = session.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found.")
    driver = session.exec(select(Driver).where(Driver.user_id == current_user.id)).first()
    if not driver or ride.driver_id != driver.id:
        raise HTTPException(status_code=403, detail="Only assigned driver can request route changes.")

    ride.route_change_approved_by_rider = False
    session.add(ride)
    session.commit()

    await realtime_manager.broadcast_to_ride(
        ride_id=ride.id,
        event_type="ROUTE_CHANGE_REQUESTED",
        data={
            "reason": request.reason,
            "new_route_polyline": request.new_route_polyline,
            "estimated_extra_km": request.estimated_extra_km,
        },
    )
    return {"message": "Route change requested from rider.", "status": "PENDING_RIDER_APPROVAL"}


@router.post("/{ride_id}/approve-route-change")
async def approve_route_change(
    ride_id: int,
    request: RouteChangeApprovalRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    ride = session.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found.")
    if ride.rider_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the rider can approve or reject route changes.")

    ride.route_change_approved_by_rider = request.approved
    if request.approved:
        ride.driver_deviation_detected = False
    session.add(ride)
    session.commit()

    await realtime_manager.broadcast_to_ride(
        ride_id=ride.id,
        event_type="ROUTE_CHANGE_DECISION",
        data={
            "approved": request.approved,
            "notes": request.notes,
        },
    )
    return {
        "message": f"Route change {'approved' if request.approved else 'rejected'} by rider.",
        "approved": request.approved,
    }


ACTIVE_RIDE_STATUSES = (
    "REQUESTED",
    "DRIVER_ASSIGNED",
    "DRIVER_ARRIVING",
    "DRIVER_ARRIVED",
    "OTP_VERIFIED",
    "IN_PROGRESS",
)


@router.get("/active")
def get_my_active_ride(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Return the caller's current trip so the client can resume it.

    The browser only caches the ride id as a convenience. After a reload, a new
    device or a role switch that cache is gone, so the client asks the server
    instead. Riders get their newest active ride, drivers the trip assigned to
    them. Declared before /{ride_id} so the literal path is not parsed as an id.
    """
    stmt = select(Ride).where(Ride.status.in_(ACTIVE_RIDE_STATUSES))
    if current_user.role == "rider":
        stmt = stmt.where(Ride.rider_id == current_user.id)
    elif current_user.role == "driver":
        driver = session.exec(
            select(Driver).where(Driver.user_id == current_user.id)
        ).first()
        if not driver:
            raise HTTPException(status_code=404, detail="No active ride.")
        stmt = stmt.where(Ride.driver_id == driver.id)
    else:
        raise HTTPException(status_code=404, detail="No active ride.")

    ride = session.exec(stmt.order_by(Ride.created_at.desc(), Ride.id.desc())).first()
    if not ride:
        raise HTTPException(status_code=404, detail="No active ride.")

    # Same rule as GET /{ride_id}: only the rider (or admin) sees the PIN.
    otp_code = None
    if current_user.role in ("rider", "admin"):
        otp_rec = session.exec(
            select(RideOTP).where(RideOTP.ride_id == ride.id)
        ).first()
        if otp_rec:
            otp_code = otp_rec.otp_code

    return {
        "id": ride.id,
        "status": ride.status,
        "pickup_address": ride.pickup_address,
        "destination_address": ride.destination_address,
        "vehicle_type": ride.vehicle_type,
        "estimated_fare": ride.estimated_fare,
        "final_fare": ride.final_fare,
        "driver_id": ride.driver_id,
        "otp_code": otp_code,
        "created_at": ride.created_at,
    }


@router.get("/{ride_id}")
def get_ride_details(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    ride = session.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found.")

    # Authorization check: only rider, assigned driver, or admin
    is_rider = ride.rider_id == current_user.id
    driver = session.get(Driver, ride.driver_id) if ride.driver_id else None
    is_driver = driver and driver.user_id == current_user.id
    is_admin = current_user.role == "admin"

    if not (is_rider or is_driver or is_admin):
        raise HTTPException(status_code=403, detail="Access denied to this ride.")

    # Get OTP only if rider or admin (Driver never sees plain OTP before verification)
    otp_code = None
    if is_rider or is_admin:
        otp_rec = session.exec(select(RideOTP).where(RideOTP.ride_id == ride.id)).first()
        if otp_rec:
            otp_code = otp_rec.otp_code

    # Driver details
    driver_info = None
    if driver:
        driver_user = session.get(User, driver.user_id)
        driver_info = {
            "id": driver.id,
            "full_name": driver_user.full_name if driver_user else "Driver",
            "phone": driver_user.phone if driver_user else "",
            "vehicle_type": driver.vehicle_type,
            "vehicle_number": driver.vehicle_number,
            "rating": driver.rating_average,
            "current_latitude": driver.current_latitude,
            "current_longitude": driver.current_longitude,
        }

    # Latest location
    latest_loc = session.exec(
        select(RideLocation)
        .where(RideLocation.ride_id == ride.id)
        .order_by(RideLocation.id.desc())
    ).first()

    return {
        "id": ride.id,
        "rider_id": ride.rider_id,
        "driver_id": ride.driver_id,
        "pickup_address": ride.pickup_address,
        "destination_address": ride.destination_address,
        "pickup_latitude": ride.pickup_latitude,
        "pickup_longitude": ride.pickup_longitude,
        "destination_latitude": ride.destination_latitude,
        "destination_longitude": ride.destination_longitude,
        "vehicle_type": ride.vehicle_type,
        "estimated_distance_km": ride.estimated_distance_km,
        "estimated_duration_mins": ride.estimated_duration_mins,
        "estimated_fare": ride.estimated_fare,
        "final_fare": ride.final_fare,
        "status": ride.status,
        "otp_code": otp_code,
        "selected_route_preference": ride.selected_route_preference,
        "selected_route_polyline": ride.selected_route_polyline,
        "driver_deviation_detected": ride.driver_deviation_detected,
        "route_change_approved_by_rider": ride.route_change_approved_by_rider,
        "driver": driver_info,
        "latest_location": {
            "latitude": latest_loc.latitude,
            "longitude": latest_loc.longitude,
            "heading": latest_loc.heading,
            "timestamp": latest_loc.timestamp.isoformat(),
        } if latest_loc else None,
        "created_at": ride.created_at,
        "started_at": ride.started_at,
        "completed_at": ride.completed_at,
    }


# ==========================================
# WebSocket Endpoint for Live Ride Tracking
# ==========================================

@router.websocket("/ws/{ride_id}")
async def websocket_ride_tracking(websocket: WebSocket, ride_id: int):
    await realtime_manager.connect(ride_id, websocket)
    try:
        while True:
            # Keep socket alive and allow client to ping
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text('{"event":"pong"}')
    except WebSocketDisconnect:
        realtime_manager.disconnect(ride_id, websocket)
