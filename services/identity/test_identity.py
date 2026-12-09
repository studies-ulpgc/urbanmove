import unittest
import uuid

from fastapi.testclient import TestClient
from main import app
from security import create_token

PASSWORD = "secreta123"


def new_email() -> str:
    return f"{uuid.uuid4().hex[:8]}@test.com"


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


class TestIdentityService(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.admin_token = create_token("admin-test", "ADMIN")

    def register(self, email: str) -> str:
        response = self.client.post("/auth/register", json={"email": email, "password": PASSWORD})
        return response.json()["user_id"]

    def login(self, email: str, password: str = PASSWORD):
        return self.client.post("/auth/login", json={"email": email, "password": password})

    def register_and_login(self) -> tuple[str, str]:
        email = new_email()
        user_id = self.register(email)
        token = self.login(email).json()["access_token"]
        return user_id, token

    def create_staff_and_login(self, role: str) -> tuple[str, str]:
        email = new_email()
        response = self.client.post(
            "/auth/staff",
            json={"email": email, "password": PASSWORD, "role": role},
            headers=auth(self.admin_token),
        )
        token = self.login(email).json()["access_token"]
        return response.json()["user_id"], token

    def test_register_login_and_me(self):
        email = new_email()
        response = self.client.post("/auth/register", json={"email": email, "password": PASSWORD})
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("password_hash", response.json())

        login = self.login(email)
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()["token_type"], "bearer")

        me = self.client.get("/auth/me", headers=auth(login.json()["access_token"]))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], email)
        self.assertEqual(me.json()["role"], "USER")

    def test_register_ignores_role(self):
        response = self.client.post(
            "/auth/register", json={"email": new_email(), "password": PASSWORD, "role": "ADMIN"}
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["role"], "USER")

    def test_duplicate_email_returns_409(self):
        email = new_email()
        self.register(email)
        response = self.client.post("/auth/register", json={"email": email, "password": PASSWORD})
        self.assertEqual(response.status_code, 409)

    def test_invalid_register_data_returns_422(self):
        for data in [
            {"email": new_email(), "password": "corta"},
            {"email": "no-es-email", "password": PASSWORD},
            {"email": new_email(), "password": "x" * 129},
        ]:
            with self.subTest(data=data):
                response = self.client.post("/auth/register", json=data)
                self.assertEqual(response.status_code, 422)

    def test_wrong_password_and_unknown_email_return_same_401(self):
        email = new_email()
        self.register(email)
        wrong_password = self.login(email, "otra-clave-123")
        unknown_email = self.login(new_email())
        self.assertEqual(wrong_password.status_code, 401)
        self.assertEqual(unknown_email.status_code, 401)
        self.assertEqual(wrong_password.json()["detail"], unknown_email.json()["detail"])

    def test_me_without_or_with_invalid_token_returns_401(self):
        _, token = self.register_and_login()
        self.assertEqual(self.client.get("/auth/me").status_code, 401)
        self.assertEqual(self.client.get("/auth/me", headers=auth("token-falso")).status_code, 401)
        self.assertEqual(self.client.get("/auth/me", headers=auth(token[:-2] + "xx")).status_code, 401)

    def test_admin_creates_staff(self):
        email = new_email()
        response = self.client.post(
            "/auth/staff",
            json={"email": email, "password": PASSWORD, "role": "MAINTENANCE"},
            headers=auth(self.admin_token),
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["role"], "MAINTENANCE")

        token = self.login(email).json()["access_token"]
        self.assertEqual(self.client.get("/auth/me", headers=auth(token)).json()["role"], "MAINTENANCE")

    def test_user_cannot_create_staff(self):
        _, token = self.register_and_login()
        response = self.client.post(
            "/auth/staff",
            json={"email": new_email(), "password": PASSWORD, "role": "ADMIN"},
            headers=auth(token),
        )
        self.assertEqual(response.status_code, 403)

    def test_user_can_delete_own_account_and_reuse_email(self):
        email = new_email()
        user_id = self.register(email)
        token = self.login(email).json()["access_token"]

        self.assertEqual(self.client.delete(f"/auth/users/{user_id}", headers=auth(token)).status_code, 204)
        self.assertEqual(self.client.get("/auth/me", headers=auth(token)).status_code, 401)
        self.assertEqual(self.login(email).status_code, 401)

        response = self.client.post("/auth/register", json={"email": email, "password": PASSWORD})
        self.assertEqual(response.status_code, 201)

    def test_user_cannot_delete_other_account(self):
        first_user_id, _ = self.register_and_login()
        _, second_token = self.register_and_login()
        response = self.client.delete(f"/auth/users/{first_user_id}", headers=auth(second_token))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_delete_any_account(self):
        user_id, _ = self.register_and_login()
        response = self.client.delete(f"/auth/users/{user_id}", headers=auth(self.admin_token))
        self.assertEqual(response.status_code, 204)

    def test_maintenance_cannot_create_staff(self):
        _, token = self.create_staff_and_login("MAINTENANCE")
        response = self.client.post(
            "/auth/staff",
            json={"email": new_email(), "password": PASSWORD, "role": "MAINTENANCE"},
            headers=auth(token),
        )
        self.assertEqual(response.status_code, 403)

    def test_maintenance_can_delete_own_account(self):
        user_id, token = self.create_staff_and_login("MAINTENANCE")
        response = self.client.delete(f"/auth/users/{user_id}", headers=auth(token))
        self.assertEqual(response.status_code, 204)

    def test_maintenance_cannot_delete_other_accounts(self):
        _, token = self.create_staff_and_login("MAINTENANCE")
        user_id, _ = self.register_and_login()
        other_staff_id, _ = self.create_staff_and_login("MAINTENANCE")
        for target in [user_id, other_staff_id]:
            with self.subTest(target=target):
                response = self.client.delete(f"/auth/users/{target}", headers=auth(token))
                self.assertEqual(response.status_code, 403)

    def test_delete_unknown_account_returns_404(self):
        response = self.client.delete("/auth/users/no-existe", headers=auth(self.admin_token))
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()