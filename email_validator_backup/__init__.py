# Minimal stub for email_validator package

class EmailNotValidError(Exception):
    """Raised when an email is not valid. Stub does not validate."""
    pass

def validate_email(email: str, *args, **kwargs):
    """Return the email unchanged and None for info dict.
    This satisfies pydantic's expectation.
    """
    return email, None
