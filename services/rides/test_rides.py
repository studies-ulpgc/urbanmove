import unittest
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import repository
from fastapi import HTTPException
from fastapi.testclient import TestClient
from gateway import AvailabilityGateway, ReservationsGateway
from main import app, get_service
from security import ALGORITHM, SECRET_KEY
from service import RideService

from shared.database import SessionLocal
from shared.testing import FakeEventPublisher


class FakeAvailabilityGateway(AvailabilityGateway):
    def __init__(self):
        self.zones: dict[str, str] = {}
        self.locked: set[str] = set()
        self.down = False

    def add_vehicle(self, zone_id: str = "ZONA-1", locked: bool = False) -> str:
        vehicle_id = f"veh-{uuid.uuid4().hex[:8]}"
        self.zones[vehicle_id] = zone_id
        if locked:
            self.locked.add(vehicle_id)
        return vehicle_id

    def lock(self, vehicle_id: str, correlation_id: str) -> dict:
        if self.down:
            raise HTTPException(status_code=503, detail="Availability service unavailable")
        if vehicle_id not in self.zones:
            raise HTTPException(status_code=404, detail="Vehicle not found")
        if vehicle_id in self.locked:
            raise HTTPException(status_code=409, detail="Vehicle not available")
        self.locked.add(vehicle_id)
        return {"vehicle_id": vehicle_id, "zone_id": self.zones[vehicle_id]}

    def release_at(self, vehicle_id: str, zone_id: str, correlation_id: str) -> None:
        if self.down:
            raise HTTPException(status_code=503, detail="Availability service unavailable")
        self.locked.discard(vehicle_id)
        self.zones[vehicle_id] = zone_id


class FakeReservationsGateway(ReservationsGateway):
    def __init__(self):
        self.reservations: dict[str, dict] = {}
        self.used_with_token: list[str] = []
        self.active_tokens: set[str] = set()
        self.down = False

    def add_reservation(self, vehicle_id: str, zone_id: str, confirmed: bool = True) -> str:
        reservation_id = f"res-{uuid.uuid4().hex[:8]}"
        self.reservations[reservation_id] = {"vehicle_id": vehicle_id, "zone_id": zone_id, "confirmed": confirmed}
        return reservation_id

    def use(self, reservation_id: str, vehicle_id: str, token: str, correlation_id: str) -> dict:
        reservation = self.reservations.get(reservation_id)
        if not reservation:
            raise HTTPException(status_code=404, detail="Reservation not found")
        if not reservation["confirmed"]:
            raise HTTPException(status_code=409, detail="Only confirmed reservations can start a ride")
        if reservation["vehicle_id"] != vehicle_id:
            raise HTTPException(status_code=409, detail="Reservation is for a different vehicle")
        self.used_with_token.append(token)
        return {"reservation_id": reservation_id, "zone_id": reservation["zone_id"], "status": "USED"}

    def find_active(self, token: str, correlation_id: str) -> dict | None:
        if self.down:
            raise HTTPException(status_code=503, detail="Reservations service unavailable")
        return {"status": "CONFIRMED"} if token in self.active_tokens else None


def token(user_id: str, role: str = "USER") -> dict:
    payload = {"sub": user_id, "role": role, "exp": datetime.now(UTC) + timedelta(hours=1)}
    return {"Authorization": f"Bearer {jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)}"}


def new_user() -> dict:
    return token(f"user-{uuid.uuid4().hex[:8]}")


class TestRideService(unittest.TestCase):
    def setUp(self):
        self.availability = FakeAvailabilityGateway()
        self.reservations = FakeReservationsGateway()
        self.publisher = FakeEventPublisher()
        app.dependency_overrides[get_service] = lambda: RideService(
            self.availability, self.reservations, self.publisher
        )
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def start(self, user: dict, vehicle_id: str, reservation_id: str | None = None):
        body = {"vehicle_id": vehicle_id, "reservation_id": reservation_id}
        return self.client.post("/rides", json=body, headers=user)

    def finish(self, user: dict, ride_id: str, zone_id: str = "ZONA-9"):
        return self.client.post(f"/rides/{ride_id}/finish", json={"destination_zone_id": zone_id}, headers=user)

    def event_types(self) -> list[str]:
        return [event[0] for event in self.publisher.published]

    def move_start_back(self, ride_id: str, minutes: float) -> None:
        with SessionLocal() as db:
            ride = repository.find_by_id(db, ride_id)
            ride.started_at = datetime.now(UTC) - timedelta(minutes=minutes)
            db.commit()

    def test_start_without_reservation_locks_vehicle(self):
        vehicle_id = self.availability.add_vehicle("ZONA-2")
        response = self.start(new_user(), vehicle_id)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "IN_PROGRESS")
        self.assertEqual(response.json()["origin_zone_id"], "ZONA-2")
        self.assertFalse(response.json()["vehicle_released"])
        self.assertIn(vehicle_id, self.availability.locked)
        self.assertEqual(self.event_types(), ["RideStarted"])

    def test_start_from_confirmed_reservation(self):
        vehicle_id = self.availability.add_vehicle("ZONA-3", locked=True)
        reservation_id = self.reservations.add_reservation(vehicle_id, "ZONA-3")
        user = new_user()
        response = self.start(user, vehicle_id, reservation_id)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["reservation_id"], reservation_id)
        self.assertEqual(response.json()["origin_zone_id"], "ZONA-3")
        self.assertEqual(self.reservations.used_with_token, [user["Authorization"].removeprefix("Bearer ")])

    def test_cannot_start_from_unconfirmed_reservation(self):
        vehicle_id = self.availability.add_vehicle(locked=True)
        reservation_id = self.reservations.add_reservation(vehicle_id, "ZONA-1", confirmed=False)
        self.assertEqual(self.start(new_user(), vehicle_id, reservation_id).status_code, 409)

    def test_cannot_have_two_rides_in_progress(self):
        user = new_user()
        self.start(user, self.availability.add_vehicle())
        response = self.start(user, self.availability.add_vehicle())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "User already has a ride in progress")

    def test_start_without_token_returns_401(self):
        response = self.client.post("/rides", json={"vehicle_id": self.availability.add_vehicle()})
        self.assertEqual(response.status_code, 401)

    def test_start_with_unavailable_or_unknown_vehicle(self):
        busy_vehicle = self.availability.add_vehicle(locked=True)
        self.assertEqual(self.start(new_user(), busy_vehicle).status_code, 409)
        self.assertEqual(self.start(new_user(), "veh-no-existe").status_code, 404)

    def test_finish_calculates_cost_and_releases_vehicle_at_destination(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle("ZONA-1")
        ride_id = self.start(user, vehicle_id).json()["ride_id"]
        self.move_start_back(ride_id, 9.5)

        response = self.finish(user, ride_id, "ZONA-4")
        self.assertEqual(response.status_code, 200)
        ride = response.json()
        self.assertEqual(ride["status"], "FINISHED")
        self.assertEqual(ride["destination_zone_id"], "ZONA-4")
        self.assertAlmostEqual(ride["duration_minutes"], 9.5, delta=0.1)
        self.assertEqual(ride["cost"], 2.5)
        self.assertTrue(ride["vehicle_released"])
        self.assertNotIn(vehicle_id, self.availability.locked)
        self.assertEqual(self.availability.zones[vehicle_id], "ZONA-4")
        self.assertIn("RideFinished", self.event_types())

    def test_cannot_finish_twice(self):
        user = new_user()
        ride_id = self.start(user, self.availability.add_vehicle()).json()["ride_id"]
        self.finish(user, ride_id)
        self.assertEqual(self.finish(user, ride_id).status_code, 409)

    def test_finish_works_when_availability_is_down_and_retry_releases_later(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle()
        ride_id = self.start(user, vehicle_id).json()["ride_id"]

        self.availability.down = True
        response = self.finish(user, ride_id, "ZONA-5")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "FINISHED")
        self.assertFalse(response.json()["vehicle_released"])
        self.assertIn(vehicle_id, self.availability.locked)

        self.availability.down = False
        retry = self.client.post("/rides/retry-releases")
        self.assertEqual(retry.status_code, 200)
        self.assertGreaterEqual(retry.json()["released"], 1)
        self.assertTrue(self.client.get(f"/rides/{ride_id}", headers=user).json()["vehicle_released"])
        self.assertEqual(self.availability.zones[vehicle_id], "ZONA-5")

    def test_other_user_cannot_access_ride(self):
        ride_id = self.start(new_user(), self.availability.add_vehicle()).json()["ride_id"]
        intruder = new_user()
        self.assertEqual(self.client.get(f"/rides/{ride_id}", headers=intruder).status_code, 403)
        self.assertEqual(self.finish(intruder, ride_id).status_code, 403)

    def test_admin_can_access_any_ride(self):
        ride_id = self.start(new_user(), self.availability.add_vehicle()).json()["ride_id"]
        response = self.client.get(f"/rides/{ride_id}", headers=token("admin-test", "ADMIN"))
        self.assertEqual(response.status_code, 200)

    def test_unknown_ride_returns_404(self):
        self.assertEqual(self.client.get("/rides/no-existe", headers=new_user()).status_code, 404)

    def test_cannot_ride_another_vehicle_while_having_an_active_reservation(self):
        user = new_user()
        self.reservations.active_tokens.add(user["Authorization"].removeprefix("Bearer "))
        response = self.start(user, self.availability.add_vehicle())
        self.assertEqual(response.status_code, 409)

    def test_can_ride_without_reservation_if_reservations_service_is_down(self):
        self.reservations.down = True
        self.assertEqual(self.start(new_user(), self.availability.add_vehicle()).status_code, 201)

    def test_get_active_ride(self):
        user = new_user()
        self.assertEqual(self.client.get("/rides/active", headers=user).status_code, 404)
        ride_id = self.start(user, self.availability.add_vehicle("ZONA-2")).json()["ride_id"]
        response = self.client.get("/rides/active", headers=user)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["ride_id"], ride_id)

    def test_finished_ride_is_no_longer_active(self):
        user = new_user()
        ride_id = self.start(user, self.availability.add_vehicle("ZONA-2")).json()["ride_id"]
        self.finish(user, ride_id)
        self.assertEqual(self.client.get("/rides/active", headers=user).status_code, 404)

if __name__ == "__main__":
    unittest.main()