from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field


def utc_now():
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    full_name: str
    email: str = Field(index=True, unique=True)
    phone: Optional[str] = None
    password_hash: str = Field(default="")
    role: str = Field(default="rider", index=True)  # 'rider', 'driver', 'admin'
    is_verified: bool = Field(default=False)
    is_active: bool = Field(default=True)  # admin kill-switch: disabled accounts cannot sign in
    emergency_contact_phone: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)


class Driver(SQLModel, table=True):
    __tablename__ = "drivers"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", unique=True)
    vehicle_type: str = Field(default="auto")  # bike, auto, car
    vehicle_number: str
    approved: bool = Field(default=False)
    is_online: bool = Field(default=False)
    current_latitude: Optional[float] = None
    current_longitude: Optional[float] = None
    last_location_update: Optional[datetime] = None
    rating_average: float = Field(default=5.0)
    total_rides: int = Field(default=0)
    created_at: datetime = Field(default_factory=utc_now)


class DriverApplication(SQLModel, table=True):
    __tablename__ = "driver_applications"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True, unique=True)
    vehicle_type: str
    vehicle_number: str
    license_number: str
    document_url: Optional[str] = None  # Driving license document URL
    aadhaar_number: Optional[str] = None
    aadhaar_url: Optional[str] = None
    selfie_url: Optional[str] = None
    face_similarity_score: Optional[float] = None  # AWS Rekognition similarity %
    face_match_status: Optional[str] = Field(default="pending")  # pending, matched, no_match, review_needed
    status: str = Field(default="pending", index=True)  # pending, approved, rejected
    rejection_reason: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    reviewed_at: Optional[datetime] = None


class Vehicle(SQLModel, table=True):
    __tablename__ = "vehicles"

    id: Optional[int] = Field(default=None, primary_key=True)
    driver_id: int = Field(foreign_key="drivers.id")
    vehicle_type: str
    registration_number: str = Field(unique=True)
    model: Optional[str] = None
    color: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)


class Ride(SQLModel, table=True):
    __tablename__ = "rides"

    id: Optional[int] = Field(default=None, primary_key=True)
    rider_id: int = Field(foreign_key="users.id", index=True)
    driver_id: Optional[int] = Field(default=None, foreign_key="drivers.id", index=True)
    pickup_address: str = Field(default="Indiranagar, Bengaluru")
    destination_address: str = Field(default="Koramangala, Bengaluru")
    pickup_latitude: float = Field(default=12.9716)
    pickup_longitude: float = Field(default=77.5946)
    destination_latitude: float = Field(default=12.9352)
    destination_longitude: float = Field(default=77.6245)
    vehicle_type: str = Field(default="auto")
    estimated_distance_km: float = Field(default=0.0)
    estimated_duration_mins: float = Field(default=0.0)
    estimated_fare: float = Field(default=0.0)
    final_fare: Optional[float] = None
    status: str = Field(default="REQUESTED", index=True)
    cancellation_reason: Optional[str] = None
    selected_route_preference: Optional[str] = Field(default="safe_short")  # safe, short, safe_short
    selected_route_polyline: Optional[str] = None  # JSON encoded or polyline string of approved route
    driver_deviation_detected: bool = Field(default=False)
    route_change_approved_by_rider: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utc_now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    updated_at: datetime = Field(default_factory=utc_now)


class OTPRequest(SQLModel, table=True):
    __tablename__ = "otp_requests"
    id: Optional[int] = Field(default=None, primary_key=True)
    phone: str = Field(index=True)
    requested_at: datetime = Field(default_factory=utc_now)


class RegistrationOTP(SQLModel, table=True):
    __tablename__ = "registration_otps"
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True)
    phone: Optional[str] = None
    otp_code: str
    attempts: int = Field(default=0)
    max_attempts: int = Field(default=5)
    is_verified: bool = Field(default=False)
    expires_at: datetime
    created_at: datetime = Field(default_factory=utc_now)


class RideOTP(SQLModel, table=True):
    __tablename__ = "ride_otps"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    ride_id: int = Field(foreign_key="rides.id", unique=True, index=True)
    otp_code: str
    verified: bool = Field(default=False)
    attempts: int = Field(default=0)
    expires_at: datetime
    created_at: datetime = Field(default_factory=utc_now)


class RideLocation(SQLModel, table=True):
    __tablename__ = "ride_locations"

    id: Optional[int] = Field(default=None, primary_key=True)
    ride_id: int = Field(foreign_key="rides.id", index=True)
    driver_id: int = Field(foreign_key="drivers.id")
    latitude: float
    longitude: float
    speed: float = Field(default=0.0)
    heading: float = Field(default=0.0)
    accuracy: float = Field(default=5.0)
    timestamp: datetime = Field(default_factory=utc_now)


class RideStatusHistory(SQLModel, table=True):
    __tablename__ = "ride_status_history"

    id: Optional[int] = Field(default=None, primary_key=True)
    ride_id: int = Field(foreign_key="rides.id", index=True)
    old_status: Optional[str] = None
    new_status: str
    notes: Optional[str] = None
    timestamp: datetime = Field(default_factory=utc_now)


class FareConfiguration(SQLModel, table=True):
    __tablename__ = "fare_configurations"

    id: Optional[int] = Field(default=None, primary_key=True)
    vehicle_type: str = Field(unique=True)
    base_fare: float = Field(default=20.0)
    rate_per_km: float = Field(default=10.0)
    rate_per_minute: float = Field(default=1.0)
    minimum_fare: float = Field(default=30.0)
    service_fee: float = Field(default=0.0)
    surge_multiplier: float = Field(default=1.0)
    is_active: bool = Field(default=True)


class EmergencyContact(SQLModel, table=True):
    __tablename__ = "emergency_contacts"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    name: str
    relationship: Optional[str] = None
    phone_number: str
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utc_now)


class EmergencyEvent(SQLModel, table=True):
    __tablename__ = "emergency_events"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    ride_id: Optional[int] = Field(default=None, foreign_key="rides.id")
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    event_type: str = Field(default="SOS_BUTTON")
    status: str = Field(default="TRIGGERED")  # TRIGGERED, ACKNOWLEDGED, RESOLVED
    delivery_status: str = Field(default="SIMULATED_TEST_MODE")
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    resolved_at: Optional[datetime] = None


class TripGuardianEvent(SQLModel, table=True):
    __tablename__ = "trip_guardian_events"

    id: Optional[int] = Field(default=None, primary_key=True)
    ride_id: int = Field(foreign_key="rides.id", index=True)
    monitoring_score: float  # R = 0.5*Dn + 0.3*Sn + 0.2*Tn
    route_deviation_km: float = Field(default=0.0)
    normalized_deviation: float = Field(default=0.0)
    stop_duration_seconds: int = Field(default=0)
    normalized_stop: float = Field(default=0.0)
    excess_duration_seconds: int = Field(default=0)
    normalized_duration: float = Field(default=0.0)
    event_type: str = Field(default="CHECKIN_REQUIRED")
    user_response: str = Field(default="PENDING")  # PENDING, IM_SAFE, NEED_HELP, AUTO_ESCALATED
    created_at: datetime = Field(default_factory=utc_now)
    responded_at: Optional[datetime] = None


class VerificationRecord(SQLModel, table=True):
    __tablename__ = "verification_records"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    document_type: str = Field(default="driving_license")
    document_url: str
    selfie_url: Optional[str] = None
    face_score: float = Field(default=0.0)
    document_score: float = Field(default=0.0)
    signal_score: float = Field(default=0.0)
    composite_score: float = Field(default=0.0)  # V = 0.5*F + 0.3*D + 0.2*G
    status: str = Field(default="pending")  # pending, approved, rejected, manual_review
    review_notes: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    reviewed_at: Optional[datetime] = None


class Payment(SQLModel, table=True):
    __tablename__ = "payments"

    id: Optional[int] = Field(default=None, primary_key=True)
    ride_id: int = Field(foreign_key="rides.id")
    user_id: int = Field(foreign_key="users.id")
    amount: float
    currency: str = Field(default="INR")
    status: str = Field(default="completed")  # pending, completed, failed
    payment_method: str = Field(default="UPI / Card (Test Gateway)")
    transaction_ref: str = Field(unique=True)
    receipt_url: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)

class RazorpayOrder(SQLModel, table=True):
    __tablename__ = "razorpay_orders"

    id: Optional[int] = Field(default=None, primary_key=True)

    order_id: str = Field(unique=True, index=True)

    ride_id: int = Field(foreign_key="rides.id", index=True)
    user_id: int = Field(foreign_key="users.id", index=True)

    amount_paise: int

    currency: str = Field(default="INR")

    status: str = Field(default="created")
    # created, pending, completed, failed

    payment_id: Optional[str] = Field(default=None, unique=True)

    payment_method: Optional[str] = None

    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Rating(SQLModel, table=True):
    __tablename__ = "ratings"

    id: Optional[int] = Field(default=None, primary_key=True)
    ride_id: int = Field(foreign_key="rides.id", unique=True)
    rider_id: int = Field(foreign_key="users.id")
    driver_id: int = Field(foreign_key="drivers.id")
    score: int = Field(default=5)
    review: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)


class Tribe(SQLModel, table=True):
    __tablename__ = "tribes"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True)
    description: Optional[str] = None
    category: str = Field(default="General")
    creator_id: int = Field(foreign_key="users.id")
    members_count: int = Field(default=1)
    is_private: bool = Field(default=False)
    created_at: datetime = Field(default_factory=utc_now)


class TribeMember(SQLModel, table=True):
    __tablename__ = "tribe_members"

    id: Optional[int] = Field(default=None, primary_key=True)
    tribe_id: int = Field(foreign_key="tribes.id")
    user_id: int = Field(foreign_key="users.id")
    role: str = Field(default="member")
    joined_at: datetime = Field(default_factory=utc_now)


class CommunityPost(SQLModel, table=True):
    __tablename__ = "community_posts"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    tribe_id: Optional[int] = Field(default=None, foreign_key="tribes.id")
    title: str
    content: str
    image_url: Optional[str] = None
    category: str = Field(default="Safety Tip")
    likes_count: int = Field(default=0)
    comments_count: int = Field(default=0)
    is_reported: bool = Field(default=False)
    created_at: datetime = Field(default_factory=utc_now)


class CommunityComment(SQLModel, table=True):
    __tablename__ = "community_comments"

    id: Optional[int] = Field(default=None, primary_key=True)
    post_id: int = Field(foreign_key="community_posts.id")
    user_id: int = Field(foreign_key="users.id")
    comment: str
    created_at: datetime = Field(default_factory=utc_now)


class CommunityLike(SQLModel, table=True):
    __tablename__ = "community_likes"

    id: Optional[int] = Field(default=None, primary_key=True)
    post_id: int = Field(foreign_key="community_posts.id")
    user_id: int = Field(foreign_key="users.id")
    created_at: datetime = Field(default_factory=utc_now)


class DrivingLesson(SQLModel, table=True):
    __tablename__ = "driving_lessons"

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    category: str  # Traffic Signs, City Driving, Night Safety, Vehicle Maintenance
    description: Optional[str] = None
    duration_minutes: int = Field(default=15)
    content_markdown: str
    quiz_json: Optional[str] = None
    order_index: int = Field(default=1)
    created_at: datetime = Field(default_factory=utc_now)


class LessonProgress(SQLModel, table=True):
    __tablename__ = "lesson_progress"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    lesson_id: int = Field(foreign_key="driving_lessons.id")
    completed: bool = Field(default=False)
    quiz_score: Optional[int] = None
    completed_at: Optional[datetime] = None


class SheFixArticle(SQLModel, table=True):
    __tablename__ = "shefix_articles"

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    category: str  # Tyres, Battery, Fuel, Emergency Checklist, Routine Care
    summary: str
    content_markdown: str
    priority_order: int = Field(default=1)
    created_at: datetime = Field(default_factory=utc_now)


class SheFixRequest(SQLModel, table=True):
    """A rider/driver asking for roadside or basic-repair assistance."""
    __tablename__ = "shefix_requests"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(index=True)
    ride_id: Optional[int] = Field(default=None, index=True)
    issue_category: str  # Tyres, Battery, Fuel, Engine, Accident, Other
    description: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    status: str = Field(default="pending")  # pending, resolved, cancelled
    created_at: datetime = Field(default_factory=utc_now)
    resolved_at: Optional[datetime] = None


class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_logs"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="users.id")
    action: str
    target_type: str
    target_id: Optional[str] = None
    details_json: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)


class Notification(SQLModel, table=True):
    __tablename__ = "notifications"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    title: str
    body: str
    type: str  # RIDE_UPDATE, SAFETY_ALERT, VERIFICATION, COMMUNITY
    reference_id: Optional[str] = None
    is_read: bool = Field(default=False)
    created_at: datetime = Field(default_factory=utc_now)


class PlatformSettings(SQLModel, table=True):
    """Single-row platform configuration edited from the admin console.

    ``id`` is pinned to 1 so there is exactly one settings record; a missing row
    is created on first read with safety defaults (Trip Guardian enabled).
    """
    __tablename__ = "platform_settings"

    id: Optional[int] = Field(default=1, primary_key=True)
    trip_guardian_enabled: bool = Field(default=True)
    updated_at: datetime = Field(default_factory=utc_now)
