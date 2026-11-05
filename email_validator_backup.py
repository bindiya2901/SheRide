# Minimal stub for email_validator required by pydantic

class EmailNotValidError(Exception):
    """Raised when an email is not valid. Stub implementation does not validate."""
    pass

def validate_email(email, *args, **kwargs):
    """Return the email unchanged and no info dict.
    This satisfies pydantic's expectation of a ``(email, info)`` tuple.
    """
    return email, None
