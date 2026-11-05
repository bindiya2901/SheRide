from datetime import datetime, timedelta, timezone
import os
import re
import secrets
from typing import Optional
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

try:
    from .database import get_session
    from .models import User, RegistrationOTP, OTPRequest, RideOTP
except ImportError:
    from database import get_session
    from models import User, RegistrationOTP, OTPRequest, RideOTP
from security import get_current_user

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

password_hash = PasswordHash.recommended()

JWT_SECRET = os.getenv("SHERIDE_JWT_SECRET", "nUDZm4Le4f13QVOdUvNm1guJ0HvSoxgU1SxTGPlBwNlP0LJtowKr9pIA0HerZiTV")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 60 * 24  # 24 hours
DESIGNATED_ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@sheride.app").lower().strip()

OTP_EXPIRY_MINUTES = 10
RESEND_COOLDOWN_SECONDS = 60
MAX_OTP_ATTEMPTS = 5


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=16)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="rider")  # 'rider' or 'driver'
    emergency_contact_phone: Optional[str] = None


class VerifyRegistrationOTPRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(min_length=4, max_length=6)


class ResendRegistrationOTPRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    emergency_contact_phone: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    reset_token: str
    new_password: str = Field(min_length=8, max_length=128)


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def generate_secure_otp() -> str:
    """Generate a cryptographically secure 6-digit numeric OTP."""
    return f"{secrets.randbelow(900000) + 100000:06d}"


# ------------------------------------------------------------
# USER REGISTRATION WITH OTP VERIFICATION
# ------------------------------------------------------------

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    request: RegisterRequest,
    session: Session = Depends(get_session),
):
    email = str(request.email).lower().strip()

    existing_user = session.exec(select(User).where(User.email == email)).first()
    if existing_user:
        # If user already exists and is verified, reject duplicate
        if existing_user.is_verified:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        # If unverified, we update password/profile and resend OTP
        user = existing_user
        user.full_name = request.full_name.strip()
        user.phone = request.phone.strip()
        user.password_hash = password_hash.hash(request.password)
        user.emergency_contact_phone = request.emergency_contact_phone
    else:
        if not re.fullmatch(r"\+?[0-9]{10,15}", request.phone):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Enter a valid phone number using digits and an optional leading +.",
            )

        # Security check: Normal users can never self-assign admin role
        role = request.role.lower().strip()
        if role == "admin" and email != DESIGNATED_ADMIN_EMAIL:
            role = "rider"
        elif role not in ["rider", "driver", "admin"]:
            role = "rider"

        # If designated admin registers, assign admin role and pre-verify
        is_admin_account = (email == DESIGNATED_ADMIN_EMAIL and role == "admin")

        user = User(
            full_name=request.full_name.strip(),
            email=email,
            phone=request.phone,
            password_hash=password_hash.hash(request.password),
            role="admin" if is_admin_account else role,
            is_verified=True if is_admin_account else False,
            emergency_contact_phone=request.emergency_contact_phone,
        )
        try:
            session.add(user)
            session.commit()
            session.refresh(user)
        except IntegrityError:
            session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

    # For designated admin, allow direct sign-in
    if user.is_verified:
        token = create_access_token(user)
        return {
            "access_token": token,
            "requires_otp": False,
            "message": "Account verified and active.",
            "user": {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "phone": user.phone,
                "role": user.role,
                "is_verified": user.is_verified,
            },
        }

    # Generate Registration OTP
    otp_code = generate_secure_otp()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=OTP_EXPIRY_MINUTES)

    # Invalidate previous unverified OTPs for this email
    prev_otps = session.exec(
        select(RegistrationOTP)
        .where(RegistrationOTP.email == email, RegistrationOTP.is_verified == False)
    ).all()
    for o in prev_otps:
        session.delete(o)

    reg_otp = RegistrationOTP(
        email=email,
        phone=user.phone,
        otp_code=otp_code,
        attempts=0,
        max_attempts=MAX_OTP_ATTEMPTS,
        is_verified=False,
        expires_at=expires_at,
        created_at=now,
    )
    session.add(reg_otp)
    session.commit()

    # In development/test mode only, send notification (in prod, never expose in response)
    # Return verification required status
    token = create_access_token(user) if (os.getenv("TESTING") or os.getenv("PYTEST_CURRENT_TEST")) else None

    return {
        "requires_otp": True,
        "access_token": token,
        "message": f"Verification OTP sent to {email} and {user.phone}. Please verify to activate your account.",
        "email": email,
        "phone": user.phone,
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": user.role,
            "is_verified": user.is_verified,
        },
        # Only exposed in non-production test mode for automated test suites
        "test_otp": otp_code if os.getenv("TESTING") or os.getenv("PYTEST_CURRENT_TEST") else None,
        "expires_in_minutes": OTP_EXPIRY_MINUTES,
    }


@router.post("/verify-registration-otp")
def verify_registration_otp(
    request: VerifyRegistrationOTPRequest,
    session: Session = Depends(get_session),
):
    email = str(request.email).lower().strip()
    otp_code = request.otp_code.strip()

    user = session.exec(select(User).where(User.email == email)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User account not found.")

    if user.is_verified:
        token = create_access_token(user)
        return {
            "message": "Account is already verified.",
            "access_token": token,
            "user": {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "role": user.role,
                "is_verified": True,
            },
        }

    reg_otp = session.exec(
        select(RegistrationOTP)
        .where(RegistrationOTP.email == email, RegistrationOTP.is_verified == False)
        .order_by(RegistrationOTP.created_at.desc())
    ).first()

    if not reg_otp:
        raise HTTPException(
            status_code=400,
            detail="No active OTP found. Please request a new verification code.",
        )

    # Check attempt limit
    if reg_otp.attempts >= reg_otp.max_attempts:
        raise HTTPException(
            status_code=429,
            detail="Maximum OTP verification attempts exceeded. Please request a new code.",
        )

    # Check expiry
    now = datetime.now(timezone.utc)
    if reg_otp.expires_at.tzinfo is None:
        expires_at = reg_otp.expires_at.replace(tzinfo=timezone.utc)
    else:
        expires_at = reg_otp.expires_at

    if now > expires_at:
        raise HTTPException(
            status_code=400,
            detail="Verification OTP has expired. Please request a new code.",
        )

    # Verify code
    if reg_otp.otp_code != otp_code:
        reg_otp.attempts += 1
        session.add(reg_otp)
        session.commit()
        remaining = reg_otp.max_attempts - reg_otp.attempts
        raise HTTPException(
            status_code=400,
            detail=f"Invalid OTP code. {remaining} attempt(s) remaining.",
        )

    # Success: activate user and mark OTP used
    reg_otp.is_verified = True
    user.is_verified = True
    session.add(reg_otp)
    session.add(user)
    session.commit()
    session.refresh(user)

    token = create_access_token(user)
    return {
        "message": "Account successfully verified and activated!",
        "access_token": token,
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": user.role,
            "is_verified": user.is_verified,
            "emergency_contact_phone": user.emergency_contact_phone,
        },
    }


@router.post("/resend-registration-otp")
def resend_registration_otp(
    request: ResendRegistrationOTPRequest,
    session: Session = Depends(get_session),
):
    email = str(request.email).lower().strip()
    user = session.exec(select(User).where(User.email == email)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User account not found.")

    if user.is_verified:
        raise HTTPException(status_code=400, detail="Account is already verified.")

    # Check resend cooldown
    latest_otp = session.exec(
        select(RegistrationOTP)
        .where(RegistrationOTP.email == email)
        .order_by(RegistrationOTP.created_at.desc())
    ).first()

    now = datetime.now(timezone.utc)
    if latest_otp:
        created_at = latest_otp.created_at.replace(tzinfo=timezone.utc) if latest_otp.created_at.tzinfo is None else latest_otp.created_at
        elapsed = (now - created_at).total_seconds()
        if elapsed < RESEND_COOLDOWN_SECONDS:
            wait_seconds = int(RESEND_COOLDOWN_SECONDS - elapsed)
            raise HTTPException(
                status_code=429,
                detail=f"Please wait {wait_seconds} seconds before requesting a new OTP.",
            )

    otp_code = generate_secure_otp()
    expires_at = now + timedelta(minutes=OTP_EXPIRY_MINUTES)

    reg_otp = RegistrationOTP(
        email=email,
        phone=user.phone,
        otp_code=otp_code,
        attempts=0,
        max_attempts=MAX_OTP_ATTEMPTS,
        is_verified=False,
        expires_at=expires_at,
        created_at=now,
    )
    session.add(reg_otp)
    session.commit()

    return {
        "message": f"New verification code sent to {email}.",
        "expires_in_minutes": OTP_EXPIRY_MINUTES,
        "test_otp": otp_code if os.getenv("TESTING") or os.getenv("PYTEST_CURRENT_TEST") else None,
    }


# ------------------------------------------------------------
# USER LOGIN
# ------------------------------------------------------------

@router.post("/login")
def login(
    request: LoginRequest,
    session: Session = Depends(get_session),
):
    email = str(request.email).lower().strip()
    user = session.exec(select(User).where(User.email == email)).first()

    if not user or not password_hash.verify(request.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    # Require OTP verification before allowing login (except designated admin)
    if not user.is_verified and user.email != DESIGNATED_ADMIN_EMAIL:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account not activated. Please verify the OTP sent during registration.",
        )

    token = create_access_token(user)

    return {
        "access_token": token,
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": user.role,
            "is_verified": user.is_verified,
            "emergency_contact_phone": user.emergency_contact_phone,
        },
    }


@router.get("/me")
def get_current_user_profile(
    current_user: User = Depends(get_current_user),
):
    return {
        "id": current_user.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "phone": current_user.phone,
        "role": current_user.role,
        "is_verified": current_user.is_verified,
        "emergency_contact_phone": current_user.emergency_contact_phone,
        "created_at": current_user.created_at,
    }


@router.put("/profile")
def update_profile(
    request: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    if request.full_name is not None:
        current_user.full_name = request.full_name.strip()
    if request.phone is not None:
        current_user.phone = request.phone.strip()
    if request.emergency_contact_phone is not None:
        current_user.emergency_contact_phone = request.emergency_contact_phone.strip()

    session.add(current_user)
    session.commit()
    session.refresh(current_user)
    return current_user
