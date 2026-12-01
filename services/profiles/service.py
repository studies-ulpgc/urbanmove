import logging

import repository
from fastapi import HTTPException
from models import UserProfile
from schemas import ProfileCreate, ProfileUpdate
from sqlalchemy.orm import Session

from shared.events import EventPublisher

logger = logging.getLogger("profiles")


class ProfileService:
    def __init__(self, publisher: EventPublisher):
        self.publisher = publisher

    def create(self, db: Session, data: ProfileCreate, correlation_id: str) -> UserProfile:
        if repository.find_by_id(db, data.user_id):
            raise HTTPException(status_code=409, detail="Profile already exists")
        if repository.find_by_email(db, data.email):
            raise HTTPException(status_code=409, detail="Email already registered")
        profile = repository.create_profile(db, data)
        self.publisher.publish("UserRegistered", self._to_event_payload(profile), correlation_id)
        logger.info(f'"Created profile {profile.user_id}", "correlation_id": "{correlation_id}"')
        return profile

    def get(self, db: Session, user_id: str) -> UserProfile:
        return self._get_or_404(db, user_id)

    def update(self, db: Session, user_id: str, data: ProfileUpdate, correlation_id: str) -> UserProfile:
        profile = self._get_or_404(db, user_id)
        repository.update_profile(db, profile, data)
        logger.info(f'"Updated profile {user_id}", "correlation_id": "{correlation_id}"')
        return profile

    def delete(self, db: Session, user_id: str, correlation_id: str) -> UserProfile:
        profile = self._get_or_404(db, user_id)
        repository.soft_delete_profile(db, profile)
        logger.info(f'"Deleted profile {user_id}", "correlation_id": "{correlation_id}"')
        return profile

    def _get_or_404(self, db: Session, user_id: str) -> UserProfile:
        profile = repository.find_by_id(db, user_id)
        if not profile or profile.deleted_at:
            raise HTTPException(status_code=404, detail="Profile not found")
        return profile

    def _to_event_payload(self, profile: UserProfile) -> dict:
        return {
            "user_id": profile.user_id,
            "preferred_vehicle_type": profile.preferred_vehicle_type,
            "created_at": profile.created_at.isoformat(),
        }