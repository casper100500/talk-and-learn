"""Tests of the API documentation (the OpenAPI schema behind the Swagger page)."""

from io import StringIO

from django.core.management import call_command


def test_schema_has_no_warnings():
    """Verify every endpoint is described: the schema builds with no warning or error."""
    call_command("spectacular", "--validate", "--fail-on-warn", stdout=StringIO())


def test_schema_describes_the_call_endpoints(api_client):
    """Verify the schema names the request and response bodies of a call."""
    response = api_client.get("/api/schema/", {"format": "json"})

    assert response.status_code == 200
    schema = response.json()
    start = schema["paths"]["/api/tutor/calls/start/"]["post"]
    assert "TutorCallStart" in str(start["requestBody"])
    assert "CallStartResponse" in str(start["responses"]["201"])
    finish = schema["paths"]["/api/tutor/conversations/{conversation_id}/finish/"]["post"]
    assert "Review" in str(finish["responses"]["200"])
    for name in ("Feedback", "Score", "Progress", "PracticeSession", "Quiz"):
        assert name in schema["components"]["schemas"]
