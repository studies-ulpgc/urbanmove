import logging
import math
import os
from datetime import UTC, datetime

import repository
from fastapi import HTTPException
from gateway import AvailabilityGateway, ReservationsGateway
from models import Ride, RideStatus
from schemas import RideFinish, RideStart
from sqlalchemy.orm import Session

from shared.events import EventPublisher

logger = logging.getLogger("rides")

UNLOCK_FEE = float(os.getenv("RIDE_UNLOCK_FEE", "1.0"))
PRICE_PER_MINUTE = float(os.getenv("RIDE_PRICE_PER_MINUTE", "0.15"))


class RideService:
    def __init__(
        self, availability: AvailabilityGateway, reservations: ReservationsGateway, publisher: EventPublisher
    ):
        self.availability = availability
        self.reservations = reservations
        self.publisher = publisher

    def start(self, db: Session, data: RideStart, current_user: dict, correlation_id: str) -> Ride:
        user_id = current_user["sub"]
        if repository.find_in_progress_by_user(db, user_id):
            raise HTTPException(status_code=409, detail="User already has a ride in progress")
        if data.reservation_id:
            reservation = self.reservations.use(
                data.reservation_id, data.vehicle_id, current_user["token"], correlation_id
            )
            origin_zone_id = reservation["zone_id"]
        else:
            if self._has_active_reservation(current_user["token"], correlation_id):
                raise HTTPException(
                    status_code=409, detail="You have an active reservation: start the ride with it or cancel it"
                )
            vehicle = self.availability.lock(data.vehicle_id, correlation_id)
            origin_zone_id = vehicle["zone_id"]
        ride = repository.create_ride(db, user_id, data.vehicle_id, origin_zone_id, data.reservation_id)
        self.publisher.publish("RideStarted", self._to_event_payload(ride), correlation_id)
        logger.info(f'"Started ride {ride.ride_id}", "correlation_id": "{correlation_id}"')
        return ride

    def get(self, db: Session, ride_id: str, current_user: dict) -> Ride:
        return self._get_owned(db, ride_id, current_user)

    def get_active(self, db: Session, current_user: dict) -> Ride:
        ride = repository.find_in_progress_by_user(db, current_user["sub"])
        if not ride:
            raise HTTPException(status_code=404, detail="No active ride")
        return ride

    def finish(self, db: Session, ride_id: str, data: RideFinish, current_user: dict, correlation_id: str) -> Ride:
        ride = self._get_owned(db, ride_id, current_user)
        if ride.status != RideStatus.IN_PROGRESS.value:
            raise HTTPException(status_code=409, detail="Ride already finished")
        finished_at = datetime.now(UTC)
        duration_minutes = (finished_at - self._as_utc(ride.started_at)).total_seconds() / 60
        cost = round(UNLOCK_FEE + PRICE_PER_MINUTE * math.ceil(duration_minutes), 2)
        repository.finish_ride(db, ride, data.destination_zone_id, finished_at, round(duration_minutes, 2), cost)
        self._try_release(db, ride, correlation_id)
        self.publisher.publish("RideFinished", self._to_event_payload(ride), correlation_id)
        logger.info(f'"Finished ride {ride_id}", "correlation_id": "{correlation_id}"')
        return ride

    def retry_releases(self, db: Session, correlation_id: str) -> int:
        released = sum(1 for ride in repository.find_unreleased(db) if self._try_release(db, ride, correlation_id))
        logger.info(f'"Released {released} pending vehicles", "correlation_id": "{correlation_id}"')
        return released

    def _has_active_reservation(self, token: str, correlation_id: str) -> bool:
        try:
            return self.reservations.find_active(token, correlation_id) is not None
        except HTTPException:
            logger.warning(f'"Could not check active reservations, continuing", "correlation_id": "{correlation_id}"')
            return False

    def _try_release(self, db: Session, ride: Ride, correlation_id: str) -> bool:
        try:
            self.availability.release_at(ride.vehicle_id, ride.destination_zone_id, correlation_id)
        except HTTPException:
            logger.warning(
                f'"Could not release {ride.vehicle_id}, will retry later", "correlation_id": "{correlation_id}"'
            )
            return False
        repository.mark_released(db, ride)
        return True

    def _get_owned(self, db: Session, ride_id: str, current_user: dict) -> Ride:
        ride = repository.find_by_id(db, ride_id)
        if not ride:
            raise HTTPException(status_code=404, detail="Ride not found")
        if ride.user_id != current_user["sub"] and current_user["role"] != "ADMIN":
            raise HTTPException(status_code=403, detail="Not allowed to access this ride")
        return ride

    def _as_utc(self, moment: datetime) -> datetime:
        return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment

    def _to_event_payload(self, ride: Ride) -> dict:
        return {
            "ride_id": ride.ride_id,
            "user_id": ride.user_id,
            "vehicle_id": ride.vehicle_id,
            "reservation_id": ride.reservation_id,
            "origin_zone_id": ride.origin_zone_id,
            "destination_zone_id": ride.destination_zone_id,
            "duration_minutes": ride.duration_minutes,
            "cost": ride.cost,
            "status": ride.status,
        }