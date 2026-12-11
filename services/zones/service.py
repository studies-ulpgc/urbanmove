import logging

import repository
from fastapi import HTTPException
from models import Zone
from schemas import ZoneCreate, ZoneUpdate
from sqlalchemy.orm import Session

logger = logging.getLogger("zones")

INITIAL_ZONES = {
    "ZONA-1": "Vegueta, Cono Sur y Tafira",
    "ZONA-2": "Centro",
    "ZONA-3": "Isleta-Puerto-Guanarteme",
    "ZONA-4": "Ciudad Alta",
    "ZONA-5": "Tamaraceite-San Lorenzo-Tenoteros",
}


class ZoneService:
    def list_active(self, db: Session) -> list[Zone]:
        return repository.find_active(db)

    def get(self, db: Session, zone_id: str) -> Zone:
        return self._get_or_404(db, zone_id)

    def create(self, db: Session, data: ZoneCreate, current_user: dict, correlation_id: str) -> Zone:
        self._ensure_admin(current_user)
        if repository.find_by_id(db, data.zone_id):
            raise HTTPException(status_code=409, detail="Zone already exists")
        zone = repository.create_zone(db, data)
        logger.info(f'"Created zone {zone.zone_id}", "correlation_id": "{correlation_id}"')
        return zone

    def update(self, db: Session, zone_id: str, data: ZoneUpdate, current_user: dict, correlation_id: str) -> Zone:
        self._ensure_admin(current_user)
        zone = self._get_or_404(db, zone_id)
        repository.update_zone(db, zone, data)
        logger.info(f'"Updated zone {zone_id}", "correlation_id": "{correlation_id}"')
        return zone

    def ensure_initial_zones(self, db: Session) -> None:
        for zone_id, name in INITIAL_ZONES.items():
            if not repository.find_by_id(db, zone_id):
                repository.create_zone(db, ZoneCreate(zone_id=zone_id, name=name))
                logger.info(f'"Created initial zone {zone_id}", "correlation_id": "startup"')

    def _ensure_admin(self, current_user: dict) -> None:
        if current_user["role"] != "ADMIN":
            raise HTTPException(status_code=403, detail="User is not administrator")

    def _get_or_404(self, db: Session, zone_id: str) -> Zone:
        zone = repository.find_by_id(db, zone_id)
        if not zone:
            raise HTTPException(status_code=404, detail="Zone not found")
        return zone