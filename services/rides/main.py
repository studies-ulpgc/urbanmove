import uuid

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from gateway import HttpAvailabilityGateway, HttpReservationsGateway
from schemas import RetryResult, RideFinish, RideResponse, RideStart
from security import decode_token
from service import RideService
from sqlalchemy.orm import Session

from shared.app_factory import create_service_app
from shared.database import Base, engine, get_db
from shared.events import SnsEventPublisher

Base.metadata.create_all(bind=engine)
app = create_service_app("rides", "UrbanMove - Rides Service")

bearer_scheme = HTTPBearer(auto_error=False)


def get_service() -> RideService:
    return RideService(HttpAvailabilityGateway(), HttpReservationsGateway(), SnsEventPublisher("rides-service"))


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    if not credentials:
        raise HTTPException(status_code=401, detail="Missing token")
    return {**decode_token(credentials.credentials), "token": credentials.credentials}


@app.post("/rides", response_model=RideResponse, status_code=201)
def start_ride(
        payload: RideStart,
        db: Session = Depends(get_db),
        service: RideService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    return service.start(db, payload, current_user, x_correlation_id or str(uuid.uuid4()))


@app.post("/rides/retry-releases", response_model=RetryResult)
def retry_releases(
        db: Session = Depends(get_db),
        service: RideService = Depends(get_service),
        x_correlation_id: str | None = Header(default=None),
):
    return RetryResult(released=service.retry_releases(db, x_correlation_id or str(uuid.uuid4())))


@app.get("/rides/active", response_model=RideResponse)
def get_active_ride(
        db: Session = Depends(get_db),
        service: RideService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
):
    return service.get_active(db, current_user)


@app.get("/rides/{ride_id}", response_model=RideResponse)
def get_ride(
        ride_id: str,
        db: Session = Depends(get_db),
        service: RideService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
):
    return service.get(db, ride_id, current_user)


@app.post("/rides/{ride_id}/finish", response_model=RideResponse)
def finish_ride(
        ride_id: str,
        payload: RideFinish,
        db: Session = Depends(get_db),
        service: RideService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    return service.finish(db, ride_id, payload, current_user, x_correlation_id or str(uuid.uuid4()))