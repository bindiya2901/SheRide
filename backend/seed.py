"""Idempotent demo seeding so the deployed app is usable immediately.

Creates the three demo accounts (rider / driver / admin), fare tables for every
vehicle tier, community tribes + posts, driving lessons and SheFix guides.
Safe to run on every startup: every insert is guarded by an existence check.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlmodel import Session, SQLModel, select

try:  # package import (uvicorn backend.main:app)
    from .database import engine
    from .models import (
        CommunityPost,
        Driver,
        DrivingLesson,
        FareConfiguration,
        SheFixArticle,
        User,
    )
except ImportError:  # top-level import (uvicorn main:app from backend/)
    from database import engine  # type: ignore
    from models import (  # type: ignore
        CommunityPost,
        Driver,
        DrivingLesson,
        FareConfiguration,
        SheFixArticle,
        User,
    )

try:
    from pwdlib import PasswordHash

    _hasher = PasswordHash.recommended()
except Exception:  # pragma: no cover
    _hasher = None


DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "SheRide@2025")

DEMO_USERS = [
    {
        "full_name": "Aarohi Sharma",
        "email": "rider@sheride.app",
        "phone": "9876543210",
        "role": "rider",
        "emergency_contact_phone": "9812345678",
    },
    {
        "full_name": "Meera Nair",
        "email": "driver@sheride.app",
        "phone": "9876543211",
        "role": "driver",
        "emergency_contact_phone": "9812345679",
    },
    {
        "full_name": "Bindiya (Admin)",
        "email": os.getenv("ADMIN_EMAIL", "admin@sheride.app").lower().strip(),
        "phone": "9876543212",
        "role": "admin",
        "emergency_contact_phone": "9812345680",
    },
]

FARES = [
    ("bike", 20.0, 7.5, 1.0, 25.0),
    ("auto", 30.0, 11.0, 1.5, 40.0),
    ("mini", 45.0, 14.0, 2.0, 60.0),
    ("sedan", 60.0, 17.0, 2.5, 80.0),
    ("suv", 80.0, 21.0, 3.0, 110.0),
]

LESSONS = [
    {
        "title": "Reading traffic signs with confidence",
        "category": "Traffic Signs",
        "description": "Mandatory, cautionary and informatory signs you meet on Indian roads.",
        "duration_minutes": 12,
        "order_index": 1,
        "content_markdown": (
            "## Why signs matter\n"
            "Signs are the cheapest safety system on the road. Recognising them a few "
            "seconds earlier gives you time to react without braking hard.\n\n"
            "### The three families\n"
            "1. **Mandatory** — red circles. Stop, no entry, speed limit, no overtaking.\n"
            "2. **Cautionary** — red triangles. School ahead, narrow bridge, hairpin bend.\n"
            "3. **Informatory** — blue rectangles. Hospital, parking, one-way, bus stop.\n\n"
            "> Tip: at night, look for the *shape* first. A triangle means danger before you "
            "can read the symbol."
        ),
        "quiz_json": '[{"q":"Red triangles warn you about?","a":["Danger ahead","Parking","Fuel"],"correct":0}]',
    },
    {
        "title": "Night driving and low-visibility safety",
        "category": "Night Safety",
        "description": "Headlight discipline, glare handling and sharing the road after dark.",
        "duration_minutes": 15,
        "order_index": 2,
        "content_markdown": (
            "## Before you start\n"
            "- Share your live trip with a trusted contact.\n"
            "- Keep your phone charged and mounted, never in your hand.\n\n"
            "## On the road\n"
            "- Dip to low beam within 150 m of oncoming traffic.\n"
            "- Never stare at oncoming headlights — track the left edge line instead.\n"
            "- Increase following distance to at least four seconds.\n\n"
            "## If you feel followed\n"
            "Drive to the nearest busy, well-lit place — a fuel station or police post — and "
            "use the in-app SOS so your emergency contacts get your live location."
        ),
        "quiz_json": '[{"q":"When should you dip headlights?","a":["Within 150m of oncoming traffic","Never","Only in rain"],"correct":0}]',
    },
    {
        "title": "City driving: junctions, lanes and patience",
        "category": "City Driving",
        "description": "Handling crowded junctions, lane discipline and aggressive traffic.",
        "duration_minutes": 18,
        "order_index": 3,
        "content_markdown": (
            "## Junctions\n"
            "Cover the brake, not the horn. Assume someone will cut across until you have "
            "clear line of sight.\n\n"
            "## Lane discipline\n"
            "Pick your lane early. Sudden lane changes in heavy traffic cause most two-wheeler "
            "collisions in Indian cities.\n\n"
            "## Staying calm\n"
            "If another driver behaves aggressively, create space instead of arguing. Your "
            "safety is worth more than being right."
        ),
        "quiz_json": '[{"q":"Best response to aggressive driver?","a":["Create space","Race them","Confront"],"correct":0}]',
    },
]

SHEFIX = [
    {
        "title": "Flat tyre on a dark road: a 6-minute fix",
        "category": "Tyres",
        "summary": "Park safely, warn traffic, and change a tyre without help.",
        "priority_order": 1,
        "content_markdown": (
            "1. Pull fully off the carriageway and switch on hazard lights.\n"
            "2. Place the warning triangle ~10 m behind the vehicle.\n"
            "3. Loosen the wheel nuts *before* jacking the car up.\n"
            "4. Jack at the marked sill point, never on the body panel.\n"
            "5. Fit the spare, hand-tighten in a star pattern, lower, then torque properly.\n"
            "6. Re-check pressure within 24 hours.\n\n"
            "> If it is late or you feel unsafe, stay locked inside and use SOS — changing a "
            "tyre is never worth a personal risk."
        ),
    },
    {
        "title": "Battery won't start? Diagnose in 3 checks",
        "category": "Battery",
        "summary": "Distinguish a flat battery from a starter or fuel problem.",
        "priority_order": 2,
        "content_markdown": (
            "1. **Lights dim when cranking?** Flat battery — jump start or call assistance.\n"
            "2. **Single click, lights strong?** Starter motor or relay.\n"
            "3. **Cranks fine but won't fire?** Fuel or ignition.\n\n"
            "Keep jumper cables in the boot and know the correct order: red to positive on "
            "both, black to donor negative then to a bare metal ground."
        ),
    },
    {
        "title": "Monthly 10-point self check",
        "category": "Routine Care",
        "summary": "A ten-minute routine that prevents most roadside breakdowns.",
        "priority_order": 3,
        "content_markdown": (
            "- Tyre pressure and tread depth\n"
            "- Engine oil level\n"
            "- Coolant level (only when cold)\n"
            "- Brake fluid\n"
            "- Wiper blades and washer fluid\n"
            "- All lights including hazards\n"
            "- Horn\n"
            "- Mirrors and seat position\n"
            "- Battery terminals for corrosion\n"
            "- Emergency kit: triangle, torch, first aid, phone charger"
        ),
    },
]

POSTS = [
    {
        "title": "Night shift? Share your route with your tribe",
        "category": "Safety Tip",
        "content": (
            "I finish at 11 pm three days a week. What changed everything for me was posting my "
            "usual route in my tribe and asking someone to keep the app open. Two minutes of "
            "effort, and I have never felt alone on that ride home."
        ),
    },
    {
        "title": "My first solo highway drive",
        "category": "Story",
        "content": (
            "Six months of city driving, then 120 km on the highway alone. I stopped twice, drank "
            "water, and refused to overtake on blind curves. Arrived tired and ridiculously proud."
        ),
    },
]


def _hash_password(password: str) -> str:
    if _hasher is None:  # pragma: no cover
        raise RuntimeError("pwdlib is required to seed demo accounts")
    return _hasher.hash(password)


def _ensure_user(session: Session, spec: Dict[str, Any]) -> User:
    existing = session.exec(select(User).where(User.email == spec["email"])).first()
    if existing:
        return existing
    user = User(
        full_name=spec["full_name"],
        email=spec["email"],
        phone=spec["phone"],
        password_hash=_hash_password(DEMO_PASSWORD),
        role=spec["role"],
        is_verified=True,
        emergency_contact_phone=spec.get("emergency_contact_phone"),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def seed_demo_data() -> Dict[str, Any]:
    """Create demo accounts and reference content if missing."""
    created: Dict[str, Any] = {"users": 0, "drivers": 0, "fares": 0, "lessons": 0, "shefix": 0, "posts": 0}

    with Session(engine) as session:
        users: Dict[str, User] = {}
        for spec in DEMO_USERS:
            before = session.exec(select(User).where(User.email == spec["email"])).first()
            user = _ensure_user(session, spec)
            users[spec["role"]] = user
            if before is None:
                created["users"] += 1

        # Approved, online driver profile so ride requests are visible immediately.
        # The driver must sit in the city the booking flow books in, because
        # /api/v1/rides/available filters requests by distance (default 15 km).
        # A driver seeded in another city never sees the demo rider's rides, even
        # though the admin console still lists them as REQUESTED.
        demo_driver_lat, demo_driver_lon = 12.9756, 77.6068  # MG Road, Bengaluru
        driver_user = users.get("driver")
        if driver_user is not None:
            driver = session.exec(select(Driver).where(Driver.user_id == driver_user.id)).first()
            if driver is None:
                driver = Driver(
                    user_id=driver_user.id,
                    vehicle_type="sedan",
                    vehicle_number="KA 05 SR 2901",
                    approved=True,
                    is_online=True,
                    current_latitude=demo_driver_lat,
                    current_longitude=demo_driver_lon,
                    rating_average=4.9,
                    total_rides=42,
                )
                session.add(driver)
                session.commit()
            elif (driver.current_latitude, driver.current_longitude) in (
                (None, None),
                (18.5204, 73.8567),  # legacy seed location (Pune)
            ):
                # Repair demo databases seeded before the location was aligned.
                driver.current_latitude = demo_driver_lat
                driver.current_longitude = demo_driver_lon
                driver.is_online = True
                session.add(driver)
                session.commit()
                created["drivers"] += 1

        # A pending driver application and an identity submission sitting in manual
        # review, so the admin console's approval queues have real rows to act on
        # in a fresh deployment. Kept out of DEMO_USERS so the three demo logins
        # (and users["rider"]) stay exactly as before.
        from models import DriverApplication, VerificationRecord  # local: optional demo rows

        applicant_email = "applicant@sheride.app"
        applicant = session.exec(select(User).where(User.email == applicant_email)).first()
        if applicant is None:
            applicant = _ensure_user(
                session,
                {
                    "full_name": "Priya Kapoor",
                    "email": applicant_email,
                    "phone": "9876543213",
                    "role": "rider",
                    "emergency_contact_phone": "9812345681",
                },
            )
            created["users"] += 1

        pending_application = session.exec(
            select(DriverApplication).where(DriverApplication.user_id == applicant.id)
        ).first()
        if pending_application is None:
            session.add(
                DriverApplication(
                    user_id=applicant.id,
                    vehicle_type="car",
                    vehicle_number="KA 05 MN 7788",
                    license_number="KA0120210098765",
                    document_url="https://sheride.demo/docs/priya-license.jpg",
                    aadhaar_number="XXXX XXXX 4321",
                    aadhaar_url="https://sheride.demo/docs/priya-aadhaar.jpg",
                    selfie_url="https://sheride.demo/docs/priya-selfie.jpg",
                    face_similarity_score=91.4,
                    face_match_status="matched",
                    status="pending",
                )
            )
            created["driver_applications"] = created.get("driver_applications", 0) + 1

        pending_verification = session.exec(
            select(VerificationRecord).where(VerificationRecord.user_id == applicant.id)
        ).first()
        if pending_verification is None:
            applicant.is_verified = False
            session.add(applicant)
            session.add(
                VerificationRecord(
                    user_id=applicant.id,
                    document_type="driving_license",
                    document_url="https://sheride.demo/docs/priya-license.jpg",
                    selfie_url="https://sheride.demo/docs/priya-selfie.jpg",
                    face_score=0.91,
                    document_score=0.86,
                    signal_score=0.75,
                    composite_score=0.5 * 0.91 + 0.3 * 0.86 + 0.2 * 0.75,
                    status="manual_review",
                )
            )
            created["verifications"] = created.get("verifications", 0) + 1
        session.commit()

        for vehicle_type, base, per_km, per_min, minimum in FARES:
            existing = session.exec(
                select(FareConfiguration).where(FareConfiguration.vehicle_type == vehicle_type)
            ).first()
            if existing is None:
                session.add(
                    FareConfiguration(
                        vehicle_type=vehicle_type,
                        base_fare=base,
                        rate_per_km=per_km,
                        rate_per_minute=per_min,
                        minimum_fare=minimum,
                        is_active=True,
                    )
                )
                created["fares"] += 1

        for lesson in LESSONS:
            existing = session.exec(
                select(DrivingLesson).where(DrivingLesson.title == lesson["title"])
            ).first()
            if existing is None:
                session.add(DrivingLesson(**lesson))
                created["lessons"] += 1

        for article in SHEFIX:
            existing = session.exec(
                select(SheFixArticle).where(SheFixArticle.title == article["title"])
            ).first()
            if existing is None:
                session.add(SheFixArticle(**article))
                created["shefix"] += 1

        session.commit()

        author = users.get("rider") or users.get("admin")
        if author is not None:
            for post in POSTS:
                existing = session.exec(
                    select(CommunityPost).where(CommunityPost.title == post["title"])
                ).first()
                if existing is None:
                    session.add(
                        CommunityPost(
                            user_id=author.id,
                            title=post["title"],
                            content=post["content"],
                            category=post["category"],
                            likes_count=12,
                            comments_count=3,
                        )
                    )
                    created["posts"] += 1
            session.commit()

    return created
