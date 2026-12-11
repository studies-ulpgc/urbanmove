import uuid

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from schemas import ZoneCreate, ZoneResponse, ZoneUpdate
from security import decode_token
from service import ZoneService
from sqlalchemy.orm import Session

from shared.app_factory import create_service_app
from shared.database import Base, SessionLocal, engine, get_db

Base.metadata.create_all(bind=engine)
app = create_service_app("zones", "UrbanMove - Zones Service")

with SessionLocal() as session:
    ZoneService().ensure_initial_zones(session)

bearer_scheme = HTTPBearer(auto_error=False)


def get_service() -> ZoneService:
    return ZoneService()


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    if not credentials:
        raise HTTPException(status_code=401, detail="Missing token")
    return decode_token(credentials.credentials)


@app.get("/zones", response_model=list[ZoneResponse])
def list_zones(
        db: Session = Depends(get_db),
        service: ZoneService = Depends(get_service),
):
    return service.list_active(db)


@app.get("/zones/{zone_id}", response_model=ZoneResponse)
def get_zone(
        zone_id: str,
        db: Session = Depends(get_db),
        service: ZoneService = Depends(get_service),
):
    return service.get(db, zone_id)


@app.post("/zones", response_model=ZoneResponse, status_code=201)
def create_zone(
        payload: ZoneCreate,
        db: Session = Depends(get_db),
        service: ZoneService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    return service.create(db, payload, current_user, x_correlation_id or str(uuid.uuid4()))


@app.patch("/zones/{zone_id}", response_model=ZoneResponse)
def update_zone(
        zone_id: str,
        payload: ZoneUpdate,
        db: Session = Depends(get_db),
        service: ZoneService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    return service.update(db, zone_id, payload, current_user, x_correlation_id or str(uuid.uuid4()))