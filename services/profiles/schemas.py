from datetime import datetime

from models import VehicleType
from pydantic import BaseModel, ConfigDict, Field

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
NAME_PATTERN = r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+( [A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*$"
PHONE_PATTERN = r"^\+?[0-9]{9,15}$"


class ProfileCreate(BaseModel):
    user_id: str
    email: str = Field(pattern=EMAIL_PATTERN)
    name: str = Field(min_length=3, pattern=NAME_PATTERN)
    phone: str = Field(pattern=PHONE_PATTERN)
    preferred_vehicle_type: VehicleType | None = None


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, pattern=NAME_PATTERN)
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    preferred_vehicle_type: VehicleType | None = None


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    user_id: str
    email: str
    name: str
    phone: str
    preferred_vehicle_type: VehicleType | None = None
    created_at: datetime
    updated_at: datetime

