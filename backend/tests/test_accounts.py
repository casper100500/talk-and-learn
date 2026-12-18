"""Tests for learner accounts: registration, login and phone sessions."""

from django.test import override_settings
from rest_framework.test import APITestCase


class AuthenticationTests(APITestCase):
    """Tests for email registration and login."""

    def test_register_login_and_me(self):
        """Verify a learner can register, log in and read their own profile."""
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
    def test_there_is_no_sign_in_without_a_key(self):
        """Verify the old development sign-in shortcut no longer exists."""
        # The old development shortcut handed out one account's key to anyone on the network.
        self.assertEqual(self.client.post("/api/auth/development-session/").status_code, 404)


class DeviceSessionTests(APITestCase):
    """Tests for signing in a phone by nickname."""

    def test_a_new_phone_gets_its_own_account_from_a_name(self):
        """Verify each new phone gets its own account and token from a nickname."""
        response = self.client.post("/api/auth/device/", {"name": "  Anna "}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["user"]["first_name"], "Anna")
        self.assertFalse(response.data["user"]["needs_name"])
        other = self.client.post("/api/auth/device/", {"name": "Bob"}, format="json")
        self.assertNotEqual(other.data["token"], response.data["token"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(self.client.get("/api/auth/me/").data["first_name"], "Anna")

    def test_a_name_is_required(self):
        """Verify an empty nickname is rejected."""
        self.assertEqual(
            self.client.post("/api/auth/device/", {"name": " "}, format="json").status_code, 400
        )

    def test_the_first_learner_is_asked_for_a_name_once(self):
        """Verify a learner without a real name is asked for one, and only once."""
        from django.contrib.auth import get_user_model
        from rest_framework.authtoken.models import Token

        user = get_user_model().objects.create_user(
            "local-learner@talk-and-learn.test", None, first_name="Learner"
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=user).key}")
        self.assertTrue(self.client.get("/api/auth/me/").data["needs_name"])
        response = self.client.patch("/api/auth/me/", {"first_name": "Mykola"}, format="json")
        self.assertFalse(response.data["needs_name"])
