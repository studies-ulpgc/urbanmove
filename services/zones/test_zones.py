import unittest
import uuid

import jwt
from fastapi.testclient import TestClient
from main import app
from security import ALGORITHM, SECRET_KEY
from service import INITIAL_ZONES, ZoneService

from shared.database import SessionLocal


def token(role: str) -> dict:
    encoded = jwt.encode({"sub": f"user-{uuid.uuid4().hex[:8]}", "role": role}, SECRET_KEY, algorithm=ALGORITHM)
    return {"Authorization": f"Bearer {encoded}"}


def new_zone_id() -> str:
    return f"ZONA-{uuid.uuid4().int % 900000 + 100}"


class TestZonesService(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.admin = token("ADMIN")

    def create_zone(self, name: str = "Zona de pruebas") -> str:
        zone_id = new_zone_id()
        response = self.client.post("/zones", json={"zone_id": zone_id, "name": name}, headers=self.admin)
        self.assertEqual(response.status_code, 201)
        return zone_id

    def listed_ids(self) -> list[str]:
        return [zone["zone_id"] for zone in self.client.get("/zones").json()]

    def test_initial_zones_are_created_on_startup(self):
        response = self.client.get("/zones")

        self.assertEqual(response.status_code, 200)
        for zone_id in INITIAL_ZONES:
            self.assertIn(zone_id, self.listed_ids())
        self.assertEqual(self.client.get("/zones/ZONA-2").json()["name"], "Centro")

    def test_initial_zones_are_not_duplicated_or_overwritten(self):
        self.client.patch("/zones/ZONA-5", json={"name": "Nombre cambiado"}, headers=self.admin)
        try:
            with SessionLocal() as session:
                ZoneService().ensure_initial_zones(session)

            self.assertEqual(self.listed_ids().count("ZONA-5"), 1)
            self.assertEqual(self.client.get("/zones/ZONA-5").json()["name"], "Nombre cambiado")
        finally:
            self.client.patch("/zones/ZONA-5", json={"name": INITIAL_ZONES["ZONA-5"]}, headers=self.admin)

    def test_list_zones_is_public(self):
        self.assertEqual(self.client.get("/zones").status_code, 200)

    def test_get_zone(self):
        zone_id = self.create_zone("Zona Get")

        response = self.client.get(f"/zones/{zone_id}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Zona Get")
        self.assertTrue(response.json()["active"])

    def test_get_unknown_zone_returns_404(self):
        self.assertEqual(self.client.get("/zones/ZONA-999999999").status_code, 404)

    def test_admin_creates_zone(self):
        zone_id = self.create_zone()

        self.assertIn(zone_id, self.listed_ids())

    def test_create_zone_without_token_returns_401(self):
        response = self.client.post("/zones", json={"zone_id": new_zone_id(), "name": "Sin token"})

        self.assertEqual(response.status_code, 401)

    def test_create_zone_as_user_returns_403(self):
        response = self.client.post("/zones", json={"zone_id": new_zone_id(), "name": "Usuario"}, headers=token("USER"))

        self.assertEqual(response.status_code, 403)

    def test_duplicate_zone_returns_409(self):
        zone_id = self.create_zone()

        response = self.client.post("/zones", json={"zone_id": zone_id, "name": "Repetida"}, headers=self.admin)

        self.assertEqual(response.status_code, 409)

    def test_invalid_zone_id_returns_422(self):
        for zone_id in ["zona-7", "ZONA-07", "ZONA-0", "ZONA-", "Z-7"]:
            response = self.client.post("/zones", json={"zone_id": zone_id, "name": "Formato"}, headers=self.admin)
            self.assertEqual(response.status_code, 422, zone_id)

    def test_short_name_returns_422(self):
        response = self.client.post("/zones", json={"zone_id": new_zone_id(), "name": "AB"}, headers=self.admin)

        self.assertEqual(response.status_code, 422)

    def test_deactivated_zone_is_hidden_from_list_but_still_found(self):
        zone_id = self.create_zone()

        response = self.client.patch(f"/zones/{zone_id}", json={"active": False}, headers=self.admin)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["active"])
        self.assertNotIn(zone_id, self.listed_ids())
        self.assertEqual(self.client.get(f"/zones/{zone_id}").status_code, 200)

    def test_reactivated_zone_is_listed_again(self):
        zone_id = self.create_zone()
        self.client.patch(f"/zones/{zone_id}", json={"active": False}, headers=self.admin)

        self.client.patch(f"/zones/{zone_id}", json={"active": True}, headers=self.admin)

        self.assertIn(zone_id, self.listed_ids())

    def test_update_name(self):
        zone_id = self.create_zone("Nombre viejo")

        response = self.client.patch(f"/zones/{zone_id}", json={"name": "Nombre nuevo"}, headers=self.admin)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Nombre nuevo")

    def test_null_name_is_ignored(self):
        zone_id = self.create_zone("Nombre fijo")

        response = self.client.patch(f"/zones/{zone_id}", json={"name": None}, headers=self.admin)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Nombre fijo")

    def test_update_unknown_zone_returns_404(self):
        response = self.client.patch("/zones/ZONA-999999999", json={"name": "Nada"}, headers=self.admin)

        self.assertEqual(response.status_code, 404)

    def test_update_zone_as_user_returns_403(self):
        response = self.client.patch("/zones/ZONA-1", json={"active": False}, headers=token("USER"))

        self.assertEqual(response.status_code, 403)
        self.assertIn("ZONA-1", self.listed_ids())


if __name__ == "__main__":
    unittest.main()