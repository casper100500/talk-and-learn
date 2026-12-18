"""Tests for learner accounts: registration, login and phone sessions."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token

pytestmark = pytest.mark.django_db


def test_register_login_and_me(api_client):
    """Verify a learner can register, log in and read their own profile."""
    register = api_client.post(
        "/api/auth/register/",
        {"email": "learner@example.com", "password": "StrongPass123!", "name": "Learner"},
        format="json",
    )
    assert register.status_code == 201
    token = register.data["token"]

    login = api_client.post(
        "/api/auth/login/",
        {"email": "learner@example.com", "password": "StrongPass123!"},
        format="json",
    )
    assert login.status_code == 200

    api_client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    me = api_client.get("/api/auth/me/")
    assert me.status_code == 200
    assert me.data["email"] == "learner@example.com"


def test_there_is_no_sign_in_without_a_key(api_client, settings):
    """Verify the old development sign-in shortcut no longer exists."""
    settings.DEBUG = True
    # The old development shortcut handed out one account's key to anyone on the network.
    assert api_client.post("/api/auth/development-session/").status_code == 404


def test_a_new_phone_gets_its_own_account_from_a_name(api_client):
    """Verify each new phone gets its own account and token from a nickname."""
    response = api_client.post("/api/auth/device/", {"name": "  Anna "}, format="json")
    assert response.status_code == 201
    assert response.data["user"]["first_name"] == "Anna"
    assert not response.data["user"]["needs_name"]
    other = api_client.post("/api/auth/device/", {"name": "Bob"}, format="json")
    assert other.data["token"] != response.data["token"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
    assert api_client.get("/api/auth/me/").data["first_name"] == "Anna"


def test_a_name_is_required(api_client):
    """Verify an empty nickname is rejected."""
    assert api_client.post("/api/auth/device/", {"name": " "}, format="json").status_code == 400


def test_the_first_learner_is_asked_for_a_name_once(api_client):
    """Verify a learner without a real name is asked for one, and only once."""
    user = get_user_model().objects.create_user(
        "local-learner@talk-and-learn.test", None, first_name="Learner"
    )
    api_client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=user).key}")
    assert api_client.get("/api/auth/me/").data["needs_name"]
    response = api_client.patch("/api/auth/me/", {"first_name": "Mykola"}, format="json")
    assert not response.data["needs_name"]
