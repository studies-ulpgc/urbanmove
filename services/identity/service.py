import logging

import repository
from fastapi import HTTPException
from models import Credential, Role
from schemas import LoginRequest, RegisterRequest, StaffCreate
from security import create_token, hash_password, verify_password
from sqlalchemy.orm import Session

logger = logging.getLogger("identity")


class IdentityService:
    def register(self, db: Session, data: RegisterRequest, correlation_id: str) -> Credential:
        return self._create_account(db, data.email, data.password, Role.USER.value, correlation_id)

    def create_staff(self, db: Session, data: StaffCreate, current_user: dict, correlation_id: str) -> Credential:
        if current_user["role"] != Role.ADMIN.value:
            raise HTTPException(status_code=403, detail="User is not administrator")
        return self._create_account(db, data.email, data.password, data.role.value, correlation_id)

    def login(self, db: Session, data: LoginRequest) -> str:
        credential = repository.find_by_email(db, data.email)
        if not credential or not verify_password(data.password, credential.password_hash, credential.password_salt):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        return create_token(credential.user_id, credential.role)

    def get_me(self, db: Session, current_user: dict) -> Credential:
        credential = repository.find_by_id(db, current_user["sub"])
        if not credential or credential.deleted_at:
            raise HTTPException(status_code=401, detail="Account not found")
        return credential

    def delete(self, db: Session, user_id: str, current_user: dict, correlation_id: str) -> None:
        if current_user["sub"] != user_id and current_user["role"] != Role.ADMIN.value:
            raise HTTPException(status_code=403, detail="Not allowed to delete this account")
        credential = repository.find_by_id(db, user_id)
        if not credential or credential.deleted_at:
            raise HTTPException(status_code=404, detail="Account not found")
        repository.soft_delete_credential(db, credential)
        logger.info(f'"Deleted account {user_id}", "correlation_id": "{correlation_id}"')

    def ensure_admin(self, db: Session, email: str, password: str) -> None:
        if not repository.find_by_email(db, email):
            self._create_account(db, email, password, Role.ADMIN.value, "startup")

    def _create_account(self, db: Session, email: str, password: str, role: str, correlation_id: str) -> Credential:
        if repository.find_by_email(db, email):
            raise HTTPException(status_code=409, detail="Email already registered")
        password_hash, password_salt = hash_password(password)
        credential = repository.create_credential(db, email, password_hash, password_salt, role)
        logger.info(f'"Created {role} account {credential.user_id}", "correlation_id": "{correlation_id}"')
        return credential