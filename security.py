# Re-export secure JWT authentication and role dependencies from backend.security
from backend.security import (
    get_current_user,
    require_role,
    JWT_SECRET,
    JWT_ALGORITHM,
    DESIGNATED_ADMIN_EMAIL,
    security,
)

__all__ = [
    "get_current_user",
    "require_role",
    "JWT_SECRET",
    "JWT_ALGORITHM",
    "DESIGNATED_ADMIN_EMAIL",
    "security",
]
