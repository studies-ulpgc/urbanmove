import uuid

from fastapi import Depends, Header
from schemas import ProfileCreate, ProfileResponse, ProfileUpdate
from service import ProfileService
from sqlalchemy.orm import Session

from shared.app_factory import create_service_app
from shared.database import Base, engine, get_db
from shared.events import SnsEventPublisher

Base.metadata.create_all(bind=engine)
app = create_service_app("profiles", "UrbanMove - Profiles Service")


def get_service() -> ProfileService:
    return ProfileService(SnsEventPublisher("profiles-service"))


@app.post("/profiles", response_model=ProfileResponse, status_code=201)
def create_profile(
        payload: ProfileCreate,
        db: Session = Depends(get_db),
        service: ProfileService = Depends(get_service),
        x_correlation_id: str | None = Header(default=None),
):
    return service.create(db, payload, x_correlation_id or str(uuid.uuid4()))


@app.get("/profiles/{user_id}", response_model=ProfileResponse)
def get_profile(
        user_id: str,
        db: Session = Depends(get_db),
        service: ProfileService = Depends(get_service),
):
    return service.get(db, user_id)


@app.patch("/profiles/{user_id}", response_model=ProfileResponse)
def update_profile(
        user_id: str,
        payload: ProfileUpdate,
        db: Session = Depends(get_db),
        service: ProfileService = Depends(get_service),
        x_correlation_id: str | None = Header(default=None),
):
    return service.update(db, user_id, payload, x_correlation_id or str(uuid.uuid4()))


@app.delete("/profiles/{user_id}", status_code=204)
def delete_profile(
        user_id: str,
        db: Session = Depends(get_db),
        service: ProfileService = Depends(get_service),
        x_correlation_id: str | None = Header(default=None),
):
    service.delete(db, user_id, x_correlation_id or str(uuid.uuid4()))