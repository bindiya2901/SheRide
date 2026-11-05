from pydantic import BaseModel, Field


class DriverApplicationRequest(BaseModel):
    vehicle_type: str = Field(pattern="^(bike|auto|car)$")
    vehicle_number: str = Field(min_length=4, max_length=20)
    license_number: str = Field(min_length=5, max_length=30)


class DriverApplicationReview(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    rejection_reason: str | None = Field(default=None, max_length=300)
