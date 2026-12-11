from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

ZONE_ID_PATTERN = r"^ZONA-[1-9][0-9]*$"


class ZoneCreate(BaseModel):
    zone_id: str = Field(pattern=ZONE_ID_PATTERN)
    name: str = Field(min_length=3, max_length=100)


class ZoneUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=100)
    active: bool | None = None


class ZoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    zone_id: str
    name: str
    active: bool
    created_at: datetime
    updated_at: datetime