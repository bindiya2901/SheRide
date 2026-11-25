from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from database import get_session
from models import EmergencyContact, EmergencyEvent, Ride, User
from realtime_manager import realtime_manager
from security import get_current_user
import os
try:
    from .twilio_service import twilio_sms_service
except ImportError:
    from twilio_service import twilio_sms_service

router = APIRouter(prefix="/api/v1/safety", tags=["Emergency & SOS"])


class EmergencyContactRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    relationship: Optional[str] = "Guardian / Family"
    phone_number: str = Field(min_length=10, max_length=16)


class TriggerSOSRequest(BaseModel):
    ride_id: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    event_type: Optional[str] = "SOS_BUTTON"
    notes: Optional[str] = "Immediate emergency alert triggered by user"


class ResolveSOSRequest(BaseModel):
    resolution_notes: Optional[str] = "Resolved after safety confirmation"


# ==========================================
# Emergency Contacts Endpoints
# ==========================================

@router.get("/emergency-contacts")
def list_emergency_contacts(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    contacts = session.exec(
        select(EmergencyContact).where(
            EmergencyContact.user_id == current_user.id,
            EmergencyContact.is_active == True,
        )
    ).all()
    return contacts


@router.post("/emergency-contacts", status_code=status.HTTP_201_CREATED)
def add_emergency_contact(
    request: EmergencyContactRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    contact = EmergencyContact(
        user_id=current_user.id,
        name=request.name.strip(),
        relationship=request.relationship,
        phone_number=request.phone_number.strip(),
        is_active=True,
    )
    session.add(contact)
    session.commit()
    session.refresh(contact)

    # Also update user's primary emergency phone if not set
    if not current_user.emergency_contact_phone:
        current_user.emergency_contact_phone = contact.phone_number
        session.add(current_user)
        session.commit()

    return {"message": "Emergency contact added successfully.", "contact": contact}


@router.delete("/emergency-contacts/{contact_id}")
def delete_emergency_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    contact = session.get(EmergencyContact, contact_id)
    if not contact or contact.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Contact not found")

    contact.is_active = False
    session.add(contact)
    session.commit()
    return {"message": "Contact removed successfully"}


# ==========================================
# SOS Trigger & Monitoring Endpoints
# ==========================================

@router.post("/sos", status_code=status.HTTP_201_CREATED)
async def trigger_sos(
    request: TriggerSOSRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    # Retrieve user's contacts
    contacts = session.exec(
        select(EmergencyContact).where(
            EmergencyContact.user_id == current_user.id,
            EmergencyContact.is_active == True,
        )
    ).all()

    contacts_list = [f"{c.name} ({c.phone_number})" for c in contacts]
    if current_user.emergency_contact_phone and not contacts_list:
        contacts_list.append(f"Primary ({current_user.emergency_contact_phone})")

    phone_numbers = [c.phone_number for c in contacts]
    if current_user.emergency_contact_phone and current_user.emergency_contact_phone not in phone_numbers:
        phone_numbers.append(current_user.emergency_contact_phone)

    is_test_mode = bool(os.getenv("TESTING") or os.getenv("PYTEST_CURRENT_TEST"))
    sms_results = []
    
    if is_test_mode or not twilio_sms_service.is_configured:
        delivery_status = "PROVIDER_NOT_CONFIGURED (TEST_MODE)" if is_test_mode else "PROVIDER_NOT_CONFIGURED"
        provider_warning = (
            "WARNING: External SMS/Telecom gateway is not configured or in test mode. "
            "Alert is recorded internally and surfaced immediately on the SheRide Admin Console."
        )
    else:
        sms_results = twilio_sms_service.dispatch_sos_alert(
            rider_name=current_user.full_name,
            contacts=phone_numbers,
            ride_id=request.ride_id,
            latitude=request.latitude,
            longitude=request.longitude,
        )
        delivered_count = sum(1 for r in sms_results if "DELIVERED" in r["status"])
        if delivered_count > 0:
            delivery_status = f"DELIVERED_TWILIO ({delivered_count}/{len(phone_numbers)} sent)"
            provider_warning = None
        else:
            err = sms_results[0].get("error") if sms_results else "Unknown gateway error"
            delivery_status = f"FAILED_PROVIDER: {err}"
            provider_warning = f"SMS delivery failed via Twilio: {err}. Please call emergency helpline 112 directly."

    sos_event = EmergencyEvent(
        user_id=current_user.id,
        ride_id=request.ride_id,
        latitude=request.latitude,
        longitude=request.longitude,
        event_type=request.event_type or "SOS_BUTTON",
        status="TRIGGERED",
        delivery_status=delivery_status,
        notes=f"{request.notes}. Target contacts: {', '.join(contacts_list) if contacts_list else 'None registered'}",
    )
    session.add(sos_event)
    session.commit()
    session.refresh(sos_event)

    # Broadcast to active ride if present
    if request.ride_id:
        await realtime_manager.broadcast_to_ride(
            ride_id=request.ride_id,
            event_type="SOS_ALERT_TRIGGERED",
            data={
                "event_id": sos_event.id,
                "user_id": current_user.id,
                "user_name": current_user.full_name,
                "latitude": request.latitude,
                "longitude": request.longitude,
                "timestamp": sos_event.created_at.isoformat(),
            },
        )

    return {
        "message": "SOS Emergency Event created successfully.",
        "event_id": sos_event.id,
        "status": sos_event.status,
        "delivery_status": sos_event.delivery_status,
        "contacts_notified_internally": contacts_list,
        "sms_dispatches": sms_results,
        "warning": provider_warning or "Emergency services and contacts alerted.",
        "timestamp": sos_event.created_at,
    }


@router.get("/sos/history")
def get_sos_history(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    query = select(EmergencyEvent)
    if current_user.role != "admin":
        query = query.where(EmergencyEvent.user_id == current_user.id)

    events = session.exec(query.order_by(EmergencyEvent.created_at.desc())).all()
    results = []
    for e in events:
        u = session.get(User, e.user_id)
        results.append({
            "id": e.id,
            "user_id": e.user_id,
            "user_name": u.full_name if u else "User",
            "user_phone": u.phone if u else "",
            "ride_id": e.ride_id,
            "latitude": e.latitude,
            "longitude": e.longitude,
            "event_type": e.event_type,
            "status": e.status,
            "delivery_status": e.delivery_status,
            "notes": e.notes,
            "created_at": e.created_at,
            "resolved_at": e.resolved_at,
        })
    return results


@router.post("/sos/{event_id}/resolve")
def resolve_sos(
    event_id: int,
    request: ResolveSOSRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    event = session.get(EmergencyEvent, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Emergency event not found")

    if event.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Unauthorized")

    event.status = "RESOLVED"
    event.resolved_at = datetime.now(timezone.utc)
    event.notes = f"{event.notes or ''} | Resolution: {request.resolution_notes}"

    session.add(event)
    session.commit()

    return {"message": "Emergency alert marked resolved.", "event_id": event.id, "status": event.status}
