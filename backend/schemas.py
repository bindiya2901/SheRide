from pydantic import BaseModel, Field


class RideRequest(BaseModel):
    rider_id: int
    pickup_address: str = Field(min_length=2, max_length=250)
    destination_address: str = Field(min_length=2, max_length=250)
    vehicle_type: str = Field(pattern="^(bike|auto|car)$")
    pickup_latitude: float | None = None
    pickup_longitude: float | None = None
    destination_latitude: float | None = None
    destination_longitude: float | None = None


class AcceptRideRequest(BaseModel):
    driver_id: int
