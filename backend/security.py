import os
from datetime import datetime, timezone
from typing import List, Optional
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from database import get_session
from models import User

security = HTTPBearer(auto_error=False)

JWT_SECRET = os.getenv("SHERIDE_JWT_SECRET", "nUDZm4Le4f13QVOdUvNm1guJ0HvSoxgU1SxTGPlBwNlP0LJtowKr9pIA0HerZiTV")
JWT_ALGORITHM = "HS256"


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    session: Session = Depends(get_session),
) -> User:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token missing or invalid",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = int(payload.get("sub"))
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = session.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    if not getattr(user, "is_active", True):
        # Disabled accounts lose live tokens too, not just new sign-ins.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been disabled. Contact SheRide support.",
        )
    return user


DESIGNATED_ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@sheride.app").lower().strip()


def require_role(allowed_roles: List[str]):
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Requires one of roles: {', '.join(allowed_roles)}",
            )
        if "admin" in allowed_roles and current_user.role == "admin":
            if current_user.email.lower().strip() != DESIGNATED_ADMIN_EMAIL:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Unauthorized admin account.",
                )
        return current_user

    return role_checker
