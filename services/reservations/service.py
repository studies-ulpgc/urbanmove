import logging
import os
from datetime import UTC, datetime, timedelta

import repository
from fastapi import HTTPException
from gateway import AvailabilityGateway
from models import Reservation, ReservationStatus
from schemas import ReservationCreate
from sqlalchemy.orm import Session

from shared.events import EventPublisher

logger = logging.getLogger("reservations")

RESERVATION_TTL_MINUTES = int(os.getenv("RESERVATION_TTL_MINUTES", "10"))
PICKUP_MINUTES = int(os.getenv("RESERVATION_PICKUP_MINUTES", "60"))


class ReservationService:
    def __init__(self, availability: AvailabilityGateway, publisher: EventPublisher):
        self.availability = availability
        self.publisher = publisher

    def create(self, db: Session, data: ReservationCreate, current_user: dict, correlation_id: str) -> Reservation:
        user_id = current_user["sub"]
        if repository.find_active_by_user(db, user_id):
            raise HTTPException(status_code=409, detail="User already has an active reservation")
        if repository.find_active_by_vehicle(db, data.vehicle_id):
            raise HTTPException(status_code=409, detail="Vehicle not available")
        vehicle = self.availability.lock(data.vehicle_id, correlation_id)
        expires_at = datetime.now(UTC) + timedelta(minutes=RESERVATION_TTL_MINUTES)
        reservation = repository.create_reservation(db, user_id, data.vehicle_id, vehicle["zone_id"], expires_at)
        self.publisher.publish("VehicleReserved", self._to_event_payload(reservation), correlation_id)
        logger.info(f'"Created reservation {reservation.reservation_id}", "correlation_id": "{correlation_id}"')
        return reservation

    def get(self, db: Session, reservation_id: str, current_user: dict) -> Reservation:
        return self._get_owned(db, reservation_id, current_user)

    def get_active(self, db: Session, current_user: dict) -> Reservation:
        reservation = repository.find_active_by_user(db, current_user["sub"])
        if not reservation:
            raise HTTPException(status_code=404, detail="No active reservation")
        return reservation

    def confirm(self, db: Session, reservation_id: str, current_user: dict, correlation_id: str) -> Reservation:
        reservation = self._get_owned(db, reservation_id, current_user)
        if reservation.status != ReservationStatus.PENDING.value:
            raise HTTPException(status_code=409, detail="Only pending reservations can be confirmed")
        if self._is_overdue(reservation):
            raise HTTPException(status_code=409, detail="Reservation has expired")
        reservation.expires_at = datetime.now(UTC) + timedelta(minutes=PICKUP_MINUTES)
        repository.update_status(db, reservation, ReservationStatus.CONFIRMED.value)
        logger.info(f'"Confirmed reservation {reservation_id}", "correlation_id": "{correlation_id}"')
        return reservation

    def cancel(self, db: Session, reservation_id: str, current_user: dict, correlation_id: str) -> Reservation:
        reservation = self._get_owned(db, reservation_id, current_user)
        if reservation.status not in repository.ACTIVE_STATUSES:
            raise HTTPException(status_code=409, detail="Only active reservations can be cancelled")
        self.availability.release(reservation.vehicle_id, correlation_id)
        repository.update_status(db, reservation, ReservationStatus.CANCELLED.value)
        self.publisher.publish("ReservationCancelled", self._to_event_payload(reservation), correlation_id)
        logger.info(f'"Cancelled reservation {reservation_id}", "correlation_id": "{correlation_id}"')
        return reservation

    def use(
        self, db: Session, reservation_id: str, vehicle_id: str, current_user: dict, correlation_id: str
    ) -> Reservation:
        reservation = self._get_owned(db, reservation_id, current_user)
        if reservation.status != ReservationStatus.CONFIRMED.value:
            raise HTTPException(status_code=409, detail="Only confirmed reservations can start a ride")
        if reservation.vehicle_id != vehicle_id:
            raise HTTPException(status_code=409, detail="Reservation is for a different vehicle")
        if self._is_overdue(reservation):
            raise HTTPException(status_code=409, detail="Reservation has expired")
        repository.update_status(db, reservation, ReservationStatus.USED.value)
        logger.info(f'"Used reservation {reservation_id}", "correlation_id": "{correlation_id}"')
        return reservation

    def expire_overdue(self, db: Session, correlation_id: str) -> int:
        expired = 0
        for reservation in repository.find_overdue(db, datetime.now(UTC)):
            try:
                self.availability.release(reservation.vehicle_id, correlation_id)
            except HTTPException:
                logger.warning(
                    f'"Could not release {reservation.vehicle_id}, will retry", "correlation_id": "{correlation_id}"'
                )
                continue
            repository.update_status(db, reservation, ReservationStatus.EXPIRED.value)
            self.publisher.publish("ReservationExpired", self._to_event_payload(reservation), correlation_id)
            expired += 1
        logger.info(f'"Expired {expired} reservations", "correlation_id": "{correlation_id}"')
        return expired

    def _get_owned(self, db: Session, reservation_id: str, current_user: dict) -> Reservation:
        reservation = repository.find_by_id(db, reservation_id)
        if not reservation:
            raise HTTPException(status_code=404, detail="Reservation not found")
        if reservation.user_id != current_user["sub"] and current_user["role"] != "ADMIN":
            raise HTTPException(status_code=403, detail="Not allowed to access this reservation")
        return reservation

    def _is_overdue(self, reservation: Reservation) -> bool:
        expires_at = reservation.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        return expires_at < datetime.now(UTC)

    def _to_event_payload(self, reservation: Reservation) -> dict:
        return {
            "reservation_id": reservation.reservation_id,
            "user_id": reservation.user_id,
            "vehicle_id": reservation.vehicle_id,
            "zone_id": reservation.zone_id,
            "status": reservation.status,
        }