"""Tests of the API documentation (the OpenAPI schema behind the Swagger page)."""

from io import StringIO

from django.core.management import call_command
from rest_framework.test import APITestCase


class ApiSchemaTests(APITestCase):
    """Verify that the API documentation is complete and describes the main bodies."""

    def test_schema_has_no_warnings(self):
        """Verify every endpoint is described: the schema builds with no warning or error."""
        call_command("spectacular", "--validate", "--fail-on-warn", stdout=StringIO())

    def test_schema_describes_the_call_endpoints(self):
        """Verify the schema names the request and response bodies of a call."""
        response = self.client.get("/api/schema/", {"format": "json"})

        self.assertEqual(response.status_code, 200)
        schema = response.json()
        start = schema["paths"]["/api/tutor/calls/start/"]["post"]
        self.assertIn("TutorCallStart", str(start["requestBody"]))
        self.assertIn("CallStartResponse", str(start["responses"]["201"]))
        finish = schema["paths"]["/api/tutor/conversations/{conversation_id}/finish/"]["post"]
        self.assertIn("Review", str(finish["responses"]["200"]))
        for name in ("Feedback", "Score", "Progress", "PracticeSession", "Quiz"):
            self.assertIn(name, schema["components"]["schemas"])
