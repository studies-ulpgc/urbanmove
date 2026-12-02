from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import Column, DateTime, String

from shared.database import Base


class VehicleType(str, Enum):
    BIKE = "BIKE"
    SCOOTER = "SCOOTER"


class UserProfile(Base):
    __tablename__ = "user_profiles"
    user_id = Column(String, primary_key=True, index=True)
    email = Column(String, nullable=True, unique=True)
    name = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    preferred_vehicle_type = Column(String, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))