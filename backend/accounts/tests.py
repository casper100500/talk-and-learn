from django.test import override_settings
from rest_framework.test import APITestCase


class AuthenticationTests(APITestCase):
    def test_register_login_and_me(self):
        register = self.client.post(
            "/api/auth/register/",
            {"email": "learner@example.com", "password": "StrongPass123!", "name": "Learner"},
            format="json",
        )
        self.assertEqual(register.status_code, 201)
        token = register.data["token"]

        login = self.client.post(
            "/api/auth/login/",
            {"email": "learner@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["email"], "learner@example.com")

    @override_settings(DEBUG=True)
    def test_development_session_is_reusable(self):
        first = self.client.post("/api/auth/development-session/")
        second = self.client.post("/api/auth/development-session/")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["token"], second.data["token"])
        self.assertEqual(first.data["user"]["name"], "Learner")

