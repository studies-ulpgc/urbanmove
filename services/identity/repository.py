import uuid
from datetime import UTC, datetime

from models import Credential
from sqlalchemy.orm import Session


def find_by_id(db: Session, user_id: str) -> Credential | None:
    return db.query(Credential).filter(Credential.user_id == user_id).first()


def find_by_email(db: Session, email: str) -> Credential | None:
    return db.query(Credential).filter(Credential.email == email).first()


def create_credential(db: Session, email: str, password_hash: str, password_salt: str, role: str) -> Credential:
    credential = Credential(
        user_id=str(uuid.uuid4()),
        email=email,
        password_hash=password_hash,
        password_salt=password_salt,
        role=role
    )
    return _persist(db, credential)


def soft_delete_credential(db: Session, credential: Credential) -> Credential:
    credential.deleted_at = datetime.now(UTC)
    credential.email = None
    return _persist(db, credential)


def _persist(db: Session, credential: Credential) -> Credential:
    db.add(credential)
    db.commit()
    db.refresh(credential)
    return credential