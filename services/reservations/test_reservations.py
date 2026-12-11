import unittest
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import jwt
from fastapi import HTTPException
from fastapi.testclient import TestClient
from gateway import AvailabilityGateway
from main import app, get_service
from security import ALGORITHM, SECRET_KEY
from service import ReservationService

from shared.testing import FakeEventPublisher


class FakeAvailabilityGateway(AvailabilityGateway):
    def __init__(self):
        self.locked: set[str] = set()
        self.vehicles: dict[str, str] = {}
        self.down = False

    def add_vehicle(self, zone_id: str = "ZONA-1") -> str:
        vehicle_id = f"veh-{uuid.uuid4().hex[:8]}"
        self.vehicles[vehicle_id] = zone_id
        return vehicle_id

    def lock(self, vehicle_id: str, correlation_id: str) -> dict:
        if self.down:
            raise HTTPException(status_code=503, detail="Availability service unavailable")
        if vehicle_id not in self.vehicles:
            raise HTTPException(status_code=404, detail="Vehicle not found")
        if vehicle_id in self.locked:
            raise HTTPException(status_code=409, detail="Vehicle not available")
        self.locked.add(vehicle_id)
        return {"vehicle_id": vehicle_id, "zone_id": self.vehicles[vehicle_id]}

    def release(self, vehicle_id: str, correlation_id: str) -> None:
        if self.down:
            raise HTTPException(status_code=503, detail="Availability service unavailable")
        self.locked.discard(vehicle_id)


def token(user_id: str, role: str = "USER") -> dict:
    payload = {"sub": user_id, "role": role, "exp": datetime.now(UTC) + timedelta(hours=1)}
    return {"Authorization": f"Bearer {jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)}"}


def new_user() -> dict:
    return token(f"user-{uuid.uuid4().hex[:8]}")


class TestReservationService(unittest.TestCase):
    def setUp(self):
        self.availability = FakeAvailabilityGateway()
        self.publisher = FakeEventPublisher()
        app.dependency_overrides[get_service] = lambda: ReservationService(self.availability, self.publisher)
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def reserve(self, user: dict, vehicle_id: str):
        return self.client.post("/reservations", json={"vehicle_id": vehicle_id}, headers=user)

    def event_types(self) -> list[str]:
        return [event[0] for event in self.publisher.published]

    def test_create_reservation_locks_vehicle_and_publishes_event(self):
        vehicle_id = self.availability.add_vehicle("ZONA-3")
        response = self.reserve(new_user(), vehicle_id)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "PENDING")
        self.assertEqual(response.json()["zone_id"], "ZONA-3")
        self.assertIn(vehicle_id, self.availability.locked)
        self.assertEqual(self.event_types(), ["VehicleReserved"])

    def test_create_without_token_returns_401(self):
        vehicle_id = self.availability.add_vehicle()
        response = self.client.post("/reservations", json={"vehicle_id": vehicle_id})
        self.assertEqual(response.status_code, 401)

    def test_vehicle_cannot_be_reserved_twice(self):
        vehicle_id = self.availability.add_vehicle()
        self.assertEqual(self.reserve(new_user(), vehicle_id).status_code, 201)
        self.assertEqual(self.reserve(new_user(), vehicle_id).status_code, 409)

    def test_user_cannot_have_two_active_reservations(self):
        user = new_user()
        self.reserve(user, self.availability.add_vehicle())
        response = self.reserve(user, self.availability.add_vehicle())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "User already has an active reservation")

    def test_unknown_vehicle_returns_404(self):
        self.assertEqual(self.reserve(new_user(), "veh-no-existe").status_code, 404)

    def test_availability_down_returns_503_and_saves_nothing(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle()
        self.availability.down = True
        self.assertEqual(self.reserve(user, vehicle_id).status_code, 503)
        self.assertEqual(self.publisher.published, [])

        self.availability.down = False
        self.assertEqual(self.reserve(user, vehicle_id).status_code, 201)

    def test_confirm_reservation(self):
        user = new_user()
        reservation_id = self.reserve(user, self.availability.add_vehicle()).json()["reservation_id"]
        response = self.client.post(f"/reservations/{reservation_id}/confirm", headers=user)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "CONFIRMED")

        again = self.client.post(f"/reservations/{reservation_id}/confirm", headers=user)
        self.assertEqual(again.status_code, 409)

    def test_cancel_releases_vehicle(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle()
        reservation_id = self.reserve(user, vehicle_id).json()["reservation_id"]

        response = self.client.post(f"/reservations/{reservation_id}/cancel", headers=user)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "CANCELLED")
        self.assertNotIn(vehicle_id, self.availability.locked)
        self.assertIn("ReservationCancelled", self.event_types())

        self.assertEqual(self.reserve(new_user(), vehicle_id).status_code, 201)

    def test_other_user_cannot_access_reservation(self):
        reservation_id = self.reserve(new_user(), self.availability.add_vehicle()).json()["reservation_id"]
        intruder = new_user()
        for method, url in [
            ("get", f"/reservations/{reservation_id}"),
            ("post", f"/reservations/{reservation_id}/confirm"),
            ("post", f"/reservations/{reservation_id}/cancel"),
        ]:
            with self.subTest(url=url):
                response = getattr(self.client, method)(url, headers=intruder)
                self.assertEqual(response.status_code, 403)

    def test_admin_can_access_any_reservation(self):
        reservation_id = self.reserve(new_user(), self.availability.add_vehicle()).json()["reservation_id"]
        response = self.client.get(f"/reservations/{reservation_id}", headers=token("admin-test", "ADMIN"))
        self.assertEqual(response.status_code, 200)

    def test_unknown_reservation_returns_404(self):
        self.assertEqual(self.client.get("/reservations/no-existe", headers=new_user()).status_code, 404)

    def test_expire_overdue_releases_vehicle(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle()
        with patch("service.RESERVATION_TTL_MINUTES", -1):
            reservation_id = self.reserve(user, vehicle_id).json()["reservation_id"]

        response = self.client.post("/reservations/expire-overdue")
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.json()["expired"], 1)

        reservation = self.client.get(f"/reservations/{reservation_id}", headers=user).json()
        self.assertEqual(reservation["status"], "EXPIRED")
        self.assertNotIn(vehicle_id, self.availability.locked)
        self.assertIn("ReservationExpired", self.event_types())

    def test_cannot_confirm_overdue_reservation(self):
        user = new_user()
        with patch("service.RESERVATION_TTL_MINUTES", -1):
            reservation_id = self.reserve(user, self.availability.add_vehicle()).json()["reservation_id"]
        response = self.client.post(f"/reservations/{reservation_id}/confirm", headers=user)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "Reservation has expired")

    def test_expire_keeps_reservation_pending_if_availability_is_down(self):
        user = new_user()
        with patch("service.RESERVATION_TTL_MINUTES", -1):
            reservation_id = self.reserve(user, self.availability.add_vehicle()).json()["reservation_id"]

        self.availability.down = True
        self.client.post("/reservations/expire-overdue")
        reservation = self.client.get(f"/reservations/{reservation_id}", headers=user).json()
        self.assertEqual(reservation["status"], "PENDING")

    def confirmed_reservation(self, user: dict, vehicle_id: str) -> str:
        reservation_id = self.reserve(user, vehicle_id).json()["reservation_id"]
        self.client.post(f"/reservations/{reservation_id}/confirm", headers=user)
        return reservation_id

    def test_use_confirmed_reservation(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle()
        reservation_id = self.confirmed_reservation(user, vehicle_id)
        response = self.client.post(
            f"/reservations/{reservation_id}/use", json={"vehicle_id": vehicle_id}, headers=user
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "USED")

    def test_cannot_use_pending_reservation(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle()
        reservation_id = self.reserve(user, vehicle_id).json()["reservation_id"]
        response = self.client.post(
            f"/reservations/{reservation_id}/use", json={"vehicle_id": vehicle_id}, headers=user
        )
        self.assertEqual(response.status_code, 409)

    def test_cannot_use_reservation_for_other_vehicle(self):
        user = new_user()
        reservation_id = self.confirmed_reservation(user, self.availability.add_vehicle())
        response = self.client.post(
            f"/reservations/{reservation_id}/use", json={"vehicle_id": "veh-otro"}, headers=user
        )
        self.assertEqual(response.status_code, 409)

    def test_confirm_gives_time_to_pick_up_and_then_expires(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle()
        with patch("service.PICKUP_MINUTES", -1):
            reservation_id = self.confirmed_reservation(user, vehicle_id)

        self.client.post("/reservations/expire-overdue")
        reservation = self.client.get(f"/reservations/{reservation_id}", headers=user).json()
        self.assertEqual(reservation["status"], "EXPIRED")
        self.assertNotIn(vehicle_id, self.availability.locked)

    def test_cannot_use_overdue_confirmed_reservation(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle()
        with patch("service.PICKUP_MINUTES", -1):
            reservation_id = self.confirmed_reservation(user, vehicle_id)
        response = self.client.post(
            f"/reservations/{reservation_id}/use", json={"vehicle_id": vehicle_id}, headers=user
        )
        self.assertEqual(response.status_code, 409)

    def test_get_active_reservation(self):
        user = new_user()
        self.assertEqual(self.client.get("/reservations/active", headers=user).status_code, 404)
        reservation_id = self.reserve(user, self.availability.add_vehicle()).json()["reservation_id"]
        response = self.client.get("/reservations/active", headers=user)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["reservation_id"], reservation_id)

    def test_after_pickup_time_another_user_can_reserve_the_vehicle(self):
        vehicle_id = self.availability.add_vehicle()
        with patch("service.PICKUP_MINUTES", -1):
            self.confirmed_reservation(new_user(), vehicle_id)

        self.client.post("/reservations/expire-overdue")
        self.assertEqual(self.reserve(new_user(), vehicle_id).status_code, 201)

    def test_confirmed_reservation_stays_active_within_pickup_time(self):
        user = new_user()
        vehicle_id = self.availability.add_vehicle()
        reservation_id = self.confirmed_reservation(user, vehicle_id)

        self.client.post("/reservations/expire-overdue")
        reservation = self.client.get(f"/reservations/{reservation_id}", headers=user).json()
        self.assertEqual(reservation["status"], "CONFIRMED")
        self.assertEqual(self.reserve(new_user(), vehicle_id).status_code, 409)


if __name__ == "__main__":
    unittest.main()