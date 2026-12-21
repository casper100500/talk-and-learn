"""Fixtures shared by the tests: a learner and API clients."""

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient


@pytest.fixture(autouse=True)
def empty_cache():
    """Start every test with an empty cache (busy models, the list of free models)."""
    cache.clear()


@pytest.fixture
def user(db):
    """Create a learner."""
    return get_user_model().objects.create_user("learner@example.com", "StrongPass123!")


@pytest.fixture
def openai_user(user):
    """Allow the learner to use the paid provider."""
    user.may_use_openai = True
    user.save()
    return user


@pytest.fixture
def api_client():
    """Return an API client that is not signed in."""
    return APIClient()


@pytest.fixture
def auth_client(user):
    """Return an API client signed in as the learner, with the learner's token."""
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=user).key}")
    return client
