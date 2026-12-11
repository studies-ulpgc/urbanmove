import uuid

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from gateway import HttpAvailabilityGateway
from schemas import ExpireResult, ReservationCreate, ReservationResponse, ReservationUse
from security import decode_token
from service import ReservationService
from sqlalchemy.orm import Session

from shared.app_factory import create_service_app
from shared.database import Base, engine, get_db
from shared.events import SnsEventPublisher

Base.metadata.create_all(bind=engine)
app = create_service_app("reservations", "UrbanMove - Reservations Service")

bearer_scheme = HTTPBearer(auto_error=False)


def get_service() -> ReservationService:
    return ReservationService(HttpAvailabilityGateway(), SnsEventPublisher("reservations-service"))


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    if not credentials:
        raise HTTPException(status_code=401, detail="Missing token")
    return decode_token(credentials.credentials)


@app.post("/reservations", response_model=ReservationResponse, status_code=201)
def create_reservation(
        payload: ReservationCreate,
        db: Session = Depends(get_db),
        service: ReservationService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    return service.create(db, payload, current_user, x_correlation_id or str(uuid.uuid4()))


@app.post("/reservations/expire-overdue", response_model=ExpireResult)
def expire_overdue(
        db: Session = Depends(get_db),
        service: ReservationService = Depends(get_service),
        x_correlation_id: str | None = Header(default=None),
):
    return ExpireResult(expired=service.expire_overdue(db, x_correlation_id or str(uuid.uuid4())))


@app.get("/reservations/active", response_model=ReservationResponse)
def get_active_reservation(
        db: Session = Depends(get_db),
        service: ReservationService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
):
    return service.get_active(db, current_user)


@app.get("/reservations/{reservation_id}", response_model=ReservationResponse)
def get_reservation(
        reservation_id: str,
        db: Session = Depends(get_db),
        service: ReservationService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
):
    return service.get(db, reservation_id, current_user)


@app.post("/reservations/{reservation_id}/confirm", response_model=ReservationResponse)
def confirm_reservation(
        reservation_id: str,
        db: Session = Depends(get_db),
        service: ReservationService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    return service.confirm(db, reservation_id, current_user, x_correlation_id or str(uuid.uuid4()))


@app.post("/reservations/{reservation_id}/cancel", response_model=ReservationResponse)
def cancel_reservation(
        reservation_id: str,
        db: Session = Depends(get_db),
        service: ReservationService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    return service.cancel(db, reservation_id, current_user, x_correlation_id or str(uuid.uuid4()))


@app.post("/reservations/{reservation_id}/use", response_model=ReservationResponse)
def use_reservation(
        reservation_id: str,
        payload: ReservationUse,
        db: Session = Depends(get_db),
        service: ReservationService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    return service.use(db, reservation_id, payload.vehicle_id, current_user, x_correlation_id or str(uuid.uuid4()))