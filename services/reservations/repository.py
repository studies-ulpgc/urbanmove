import uuid
from datetime import datetime

from models import Reservation, ReservationStatus
from sqlalchemy.orm import Session

ACTIVE_STATUSES = [ReservationStatus.PENDING.value, ReservationStatus.CONFIRMED.value]


def find_by_id(db: Session, reservation_id: str) -> Reservation | None:
    return db.query(Reservation).filter(Reservation.reservation_id == reservation_id).first()


def find_active_by_vehicle(db: Session, vehicle_id: str) -> Reservation | None:
    return (
        db.query(Reservation)
        .filter(Reservation.vehicle_id == vehicle_id)
        .filter(Reservation.status.in_(ACTIVE_STATUSES))
        .first()
    )


def find_active_by_user(db: Session, user_id: str) -> Reservation | None:
    return (
        db.query(Reservation)
        .filter(Reservation.user_id == user_id)
        .filter(Reservation.status.in_(ACTIVE_STATUSES))
        .first()
    )


def find_overdue(db: Session, now: datetime) -> list[Reservation]:
    return (
        db.query(Reservation)
        .filter(Reservation.status == ReservationStatus.PENDING.value)
        .filter(Reservation.expires_at < now)
        .all()
    )


def create_reservation(db: Session, user_id: str, vehicle_id: str, zone_id: str, expires_at: datetime) -> Reservation:
    reservation = Reservation(
        reservation_id=str(uuid.uuid4()),
        user_id = user_id,
        vehicle_id = vehicle_id,
        zone_id = zone_id,
        expires_at = expires_at
    )
    return _persist(db, reservation)


def update_status(db: Session, reservation: Reservation, status: str) -> Reservation:
    reservation.status = status
    return _persist(db, reservation)


def _persist(db: Session, reservation: Reservation) -> Reservation:
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation