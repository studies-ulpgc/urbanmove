from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import Column, DateTime, String

from shared.database import Base


class ReservationStatus(str, Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"
    USED = "USED"


class Reservation(Base):
    __tablename__ = "reservations"
    reservation_id = Column(String, primary_key=True, index=True)
    user_id = Column(String, index=True, nullable=False)
    vehicle_id = Column(String, index=True, nullable=False)
    zone_id = Column(String, nullable=False)
    status = Column(String, nullable=False, default=ReservationStatus.PENDING.value)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))