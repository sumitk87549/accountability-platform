import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_health_ok(api_client: APIClient):
    resp = api_client.get("/api/health/")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
