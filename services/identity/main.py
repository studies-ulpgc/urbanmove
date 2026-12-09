import os
import uuid

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from schemas import LoginRequest, RegisterRequest, StaffCreate, TokenResponse, UserResponse
from security import decode_token
from service import IdentityService
from sqlalchemy.orm import Session

from shared.app_factory import create_service_app
from shared.database import Base, SessionLocal, engine, get_db

Base.metadata.create_all(bind=engine)
app = create_service_app("identity", "UrbanMove - Identity Service")

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
if ADMIN_EMAIL and ADMIN_PASSWORD:
    with SessionLocal() as session:
        IdentityService().ensure_admin(session, ADMIN_EMAIL, ADMIN_PASSWORD)


def get_service() -> IdentityService:
    return IdentityService()


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    if not credentials:
        raise HTTPException(status_code=401, detail="Missing token")
    return decode_token(credentials.credentials)

@app.post("/auth/register", response_model=UserResponse, status_code=201)
def register(
        payload: RegisterRequest,
        db: Session = Depends(get_db),
        service: IdentityService = Depends(get_service),
        x_correlation_id: str | None = Header(default=None),
):
    return service.register(db, payload, x_correlation_id or str(uuid.uuid4()))


@app.post("/auth/login", response_model=TokenResponse)
def login(
        payload: LoginRequest,
        db: Session = Depends(get_db),
        service: IdentityService = Depends(get_service),
):
    return TokenResponse(access_token=service.login(db, payload))


@app.get("/auth/me", response_model=UserResponse)
def get_me(
        db: Session = Depends(get_db),
        service: IdentityService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
):
    return service.get_me(db, current_user)


@app.post("/auth/staff", response_model=UserResponse, status_code=201)
def create_staff(
        payload: StaffCreate,
        db: Session = Depends(get_db),
        service: IdentityService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    return service.create_staff(db, payload, current_user, x_correlation_id or str(uuid.uuid4()))


@app.delete("/auth/users/{user_id}", status_code=204)
def delete_user(
        user_id: str,
        db: Session = Depends(get_db),
        service: IdentityService = Depends(get_service),
        current_user: dict = Depends(get_current_user),
        x_correlation_id: str | None = Header(default=None),
):
    service.delete(db, user_id, current_user, x_correlation_id or str(uuid.uuid4()))
