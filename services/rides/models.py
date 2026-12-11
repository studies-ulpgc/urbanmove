from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import Boolean, Column, DateTime, Float, String

from shared.database import Base


class RideStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"
    FINISHED = "FINISHED"


class Ride(Base):
    __tablename__ = "rides"
    ride_id = Column(String, primary_key=True, index=True)
    user_id = Column(String, index=True, nullable=False)
    vehicle_id = Column(String, index=True, nullable=False)
    reservation_id = Column(String, nullable=True)
    origin_zone_id = Column(String, nullable=False)
    destination_zone_id = Column(String, nullable=True)
    status = Column(String, nullable=False, default=RideStatus.IN_PROGRESS.value)
    started_at = Column(DateTime, default=lambda: datetime.now(UTC))
    finished_at = Column(DateTime, nullable=True)
    duration_minutes = Column(Float, nullable=True)
    cost = Column(Float, nullable=True)
    vehicle_released = Column(Boolean, nullable=False, default=False)