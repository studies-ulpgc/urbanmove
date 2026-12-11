from datetime import datetime

from models import RideStatus
from pydantic import BaseModel, ConfigDict, Field


class RideStart(BaseModel):
    vehicle_id: str = Field(min_length=1)
    reservation_id: str | None = None


class RideFinish(BaseModel):
    destination_zone_id: str = Field(min_length=1)


class RideResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ride_id: str
    user_id: str
    vehicle_id: str
    reservation_id: str | None
    origin_zone_id: str
    destination_zone_id: str | None
    status: RideStatus
    started_at: datetime
    finished_at: datetime | None
    duration_minutes: float | None
    cost: float | None
    vehicle_released: bool


class RetryResult(BaseModel):
    released: int