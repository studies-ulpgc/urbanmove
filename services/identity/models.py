from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import Column, DateTime, String

from shared.database import Base


class Role(str, Enum):
    USER = "USER"
    MAINTENANCE = "MAINTENANCE"
    ADMIN = "ADMIN"


class Credential(Base):
    __tablename__ = "credentials"
    user_id = Column(String, primary_key=True, index=True)
    email = Column(String, nullable=True, unique=True)
    password_hash = Column(String, nullable=False)
    password_salt = Column(String, nullable=False)
    role = Column(String, nullable=False, default=Role.USER.value)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))