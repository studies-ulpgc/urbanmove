from datetime import UTC, datetime

from models import UserProfile
from schemas import ProfileCreate, ProfileUpdate
from sqlalchemy.orm import Session


def find_by_id(db: Session, user_id: str) -> UserProfile | None:
    return db.query(UserProfile).filter(UserProfile.user_id == user_id).first()


def find_by_email(db: Session, email: str) -> UserProfile | None:
    return db.query(UserProfile).filter(UserProfile.email == email).first()


def create_profile(db: Session, data: ProfileCreate) -> UserProfile:
    profile = UserProfile(**data.model_dump(mode="json"))
    return _persist(db, profile)


def update_profile(db: Session, profile: UserProfile, data: ProfileUpdate) -> UserProfile:
    for field, value in data.model_dump(mode="json", exclude_unset=True).items():
        setattr(profile, field, value)
    return _persist(db, profile)


def soft_delete_profile(db: Session, profile: UserProfile) -> UserProfile:
    profile.deleted_at = datetime.now(UTC)
    profile.email = None
    profile.name = None
    profile.phone = None
    return _persist(db, profile)


def _persist(db: Session, profile: UserProfile) -> UserProfile:
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile