import uuid
from datetime import datetime

from models import Ride, RideStatus
from sqlalchemy.orm import Session


def find_by_id(db: Session, ride_id: str) -> Ride | None:
    return db.query(Ride).filter(Ride.ride_id == ride_id).first()


def find_in_progress_by_user(db: Session, user_id: str) -> Ride | None:
    return (
        db.query(Ride)
        .filter(Ride.user_id == user_id)
        .filter(Ride.status == RideStatus.IN_PROGRESS.value)
        .first()
    )


def find_unreleased(db: Session) -> list[Ride]:
    return (
        db.query(Ride)
        .filter(Ride.status == RideStatus.FINISHED.value)
        .filter(Ride.vehicle_released.is_(False))
        .all()
    )


def create_ride(
    db: Session, user_id: str, vehicle_id: str, origin_zone_id: str, reservation_id: str | None
) -> Ride:
    ride = Ride(
        ride_id=str(uuid.uuid4()),
        user_id=user_id,
        vehicle_id=vehicle_id,
        origin_zone_id=origin_zone_id,
        reservation_id=reservation_id,
    )
    return _persist(db, ride)


def finish_ride(
    db: Session, ride: Ride, destination_zone_id: str, finished_at: datetime, duration_minutes: float, cost: float
) -> Ride:
    ride.destination_zone_id = destination_zone_id
    ride.finished_at = finished_at
    ride.duration_minutes = duration_minutes
    ride.cost = cost
    ride.status = RideStatus.FINISHED.value
    return _persist(db, ride)


def mark_released(db: Session, ride: Ride) -> Ride:
    ride.vehicle_released = True
    return _persist(db, ride)


def _persist(db: Session, ride: Ride) -> Ride:
    db.add(ride)
    db.commit()
    db.refresh(ride)
    return ride