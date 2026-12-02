import unittest
import uuid

from fastapi.testclient import TestClient
from main import app, get_service
from service import ProfileService

from shared.testing import FakeEventPublisher


def new_profile() -> dict:
    unique = uuid.uuid4().hex[:8]
    return {
        "user_id": f"user-{unique}",
        "email": f"{unique}@test.com",
        "name": "Laura Perez",
        "phone": "600123456",
    }


class TestInventoryService(unittest.TestCase):
    def setUp(self):
        self.fake_publisher = FakeEventPublisher()
        app.dependency_overrides[get_service] = lambda: ProfileService(self.fake_publisher)
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_create_and_get_profile(self):
        profile = new_profile()
        response = self.client.post("/profiles", json=profile)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.fake_publisher.published[0][0], "UserRegistered")
        self.assertNotIn("email", self.fake_publisher.published[0][1])

        get_response = self.client.get(f"/profiles/{profile['user_id']}")
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.json()["name"], "Laura Perez")

    def test_duplicate_user_id_returns_409(self):
        profile = new_profile()
        self.client.post("/profiles", json=profile)

        duplicate = new_profile()
        duplicate["user_id"] = profile["user_id"]
        response = self.client.post("/profiles", json=duplicate)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "Profile already exists")

    def test_duplicate_email_returns_409(self):
        profile = new_profile()
        self.client.post("/profiles", json=profile)

        duplicate = new_profile()
        duplicate["email"] = profile["email"]
        response = self.client.post("/profiles", json=duplicate)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "Email already registered")

    def test_invalid_email_returns_422(self):
        for email in ["hola", "hola@gmail", "hola@.com", "@gmail.com"]:
            with self.subTest(email=email):
                profile = new_profile()
                profile["email"] = email
                response = self.client.post("/profiles", json=profile)
                self.assertEqual(response.status_code, 422)

    def test_invalid_name_returns_422(self):
        for name in ["j", "jj", "Hola123", "Paco_José"]:
            with self.subTest(name=name):
                profile = new_profile()
                profile["name"] = name
                response = self.client.post("/profiles", json=profile)
                self.assertEqual(response.status_code, 422)

    def test_invalid_phone_returns_422(self):
        for phone in ["12345678", "1234567890123456", "JaJA", "1234567o"]:
            with self.subTest(phone=phone):
                profile = new_profile()
                profile["phone"] = phone
                response = self.client.post("/profiles", json=profile)
                self.assertEqual(response.status_code, 422)

    def test_partial_update_keeps_other_fields(self):
        profile = new_profile()
        self.client.post("/profiles", json=profile)

        response = self.client.patch(f"/profiles/{profile['user_id']}", json={"name": "Marta Gil"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Marta Gil")
        self.assertEqual(response.json()["phone"], profile["phone"])

    def test_unknown_profile_returns_404(self):
        url = "/profiles/user-no-existe"

        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, json={"name": "Marta Gil"}).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_delete_hides_profile(self):
        profile = new_profile()
        url = f"/profiles/{profile['user_id']}"
        self.client.post("/profiles", json=profile)

        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_email_can_be_reused_after_delete(self):
        profile = new_profile()
        self.client.post("/profiles", json=profile)

        response_deletion = self.client.delete(f"/profiles/{profile['user_id']}")
        self.assertEqual(response_deletion.status_code, 204)

        same_email_profile = new_profile()
        same_email_profile["email"] = profile["email"]
        response_creation = self.client.post("/profiles", json=same_email_profile)
        self.assertEqual(response_creation.status_code, 201)


if __name__ == "__main__":
    unittest.main()