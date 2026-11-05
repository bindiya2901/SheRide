from fastapi import Depends, HTTPException, status
from models import User

def get_current_user():
    """Placeholder dependency for authentication.
    Returns a dummy User instance. In production this would verify a token.
    """
    return User(
        id=0,
        full_name="Test User",
        email="test@example.com",
        phone="+1234567890",
        password_hash="",
        role="rider",
        is_verified=False,
        emergency_contact_phone=None,
    )

def require_role(allowed_roles: list):
    """Dependency placeholder that ensures the current user has one of the allowed roles.
    In the test environment we simply return a dummy admin user regardless of the input.
    """
    def dependency():
        # Return a User object with role 'admin' to satisfy role checks.
        return User(
            id=0,
            full_name="Test Admin",
            email="admin@example.com",
            phone="+1234567890",
            password_hash="",
            role="admin",
            is_verified=True,
            emergency_contact_phone=None,
        )
    return dependency
