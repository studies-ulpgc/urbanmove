from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, String

from shared.database import Base


class Zone(Base):
    __tablename__ = "zones"
    zone_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))