from models import Zone
from schemas import ZoneCreate, ZoneUpdate
from sqlalchemy.orm import Session


def find_by_id(db: Session, zone_id: str) -> Zone | None:
    return db.query(Zone).filter(Zone.zone_id == zone_id).first()


def find_active(db: Session) -> list[Zone]:
    return db.query(Zone).filter(Zone.active.is_(True)).order_by(Zone.zone_id).all()


def create_zone(db: Session, data: ZoneCreate) -> Zone:
    zone = Zone(**data.model_dump())
    return _persist(db, zone)


def update_zone(db: Session, zone: Zone, data: ZoneUpdate) -> Zone:
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(zone, field, value)
    return _persist(db, zone)


def _persist(db: Session, zone: Zone) -> Zone:
    db.add(zone)
    db.commit()
    db.refresh(zone)
    return zone