from datetime import datetime

from models import ReservationStatus
from pydantic import BaseModel, ConfigDict, Field


class ReservationCreate(BaseModel):
    vehicle_id: str = Field(min_length=1)


class ReservationUse(BaseModel):
    vehicle_id: str = Field(min_length=1)


class ReservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reservation_id: str
    user_id: str
    vehicle_id: str
    zone_id: str
    status: ReservationStatus
    expires_at: datetime
    created_at: datetime
    updated_at: datetime


class ExpireResult(BaseModel):
    expired: int