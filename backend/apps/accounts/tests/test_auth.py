import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()

pytestmark = pytest.mark.django_db


def make_user(email="user@example.com", password="Str0ng!Pass", **extra):
    return User.objects.create_user(email=email, password=password, **extra)


class TestSignup:
    def test_signup_creates_user_and_logs_in(self, api_client: APIClient):
        resp = api_client.post(
            "/api/v1/auth/signup/",
            {
                "email": "new@example.com",
                "password": "Str0ng!Pass",
                "password_confirm": "Str0ng!Pass",
            },
        )
        assert resp.status_code == 201
        assert resp.json()["email"] == "new@example.com"
        assert resp.json()["role"] == "USER"
        # Session cookie set -> me endpoint works
        me = api_client.get("/api/v1/auth/me/")
        assert me.status_code == 200
        assert me.json()["email"] == "new@example.com"

    def test_signup_duplicate_email_rejected(self, api_client: APIClient):
        make_user(email="dup@example.com")
        resp = api_client.post(
            "/api/v1/auth/signup/",
            {
                "email": "dup@example.com",
                "password": "Str0ng!Pass",
                "password_confirm": "Str0ng!Pass",
            },
        )
        assert resp.status_code == 400

    def test_signup_password_mismatch_rejected(self, api_client: APIClient):
        resp = api_client.post(
            "/api/v1/auth/signup/",
            {
                "email": "x@example.com",
                "password": "Str0ng!Pass",
                "password_confirm": "different",
            },
        )
        assert resp.status_code == 400

    def test_signup_weak_password_rejected(self, api_client: APIClient):
        resp = api_client.post(
            "/api/v1/auth/signup/",
            {
                "email": "weak@example.com",
                "password": "12345678",
                "password_confirm": "12345678",
            },
        )
        assert resp.status_code == 400
        assert resp.json()["code"] == "invalid_password"

    def test_signup_cannot_set_role(self, api_client: APIClient):
        resp = api_client.post(
            "/api/v1/auth/signup/",
            {
                "email": "escalate@example.com",
                "password": "Str0ng!Pass",
                "password_confirm": "Str0ng!Pass",
                "role": "ADMIN",
            },
        )
        assert resp.status_code == 201
        assert resp.json()["role"] == "USER"


class TestLogin:
    def test_login_success(self, api_client: APIClient):
        make_user()
        resp = api_client.post(
            "/api/v1/auth/login/",
            {"email": "user@example.com", "password": "Str0ng!Pass"},
        )
        assert resp.status_code == 200
        assert resp.json()["email"] == "user@example.com"

    def test_login_wrong_password(self, api_client: APIClient):
        make_user()
        resp = api_client.post(
            "/api/v1/auth/login/",
            {"email": "user@example.com", "password": "wrong-password"},
        )
        assert resp.status_code == 400
        assert resp.json()["code"] == "invalid_credentials"

    def test_login_unknown_email(self, api_client: APIClient):
        resp = api_client.post(
            "/api/v1/auth/login/",
            {"email": "ghost@example.com", "password": "whatever1"},
        )
        assert resp.status_code == 400


class TestSession:
    def test_me_requires_auth(self, api_client: APIClient):
        resp = api_client.get("/api/v1/auth/me/")
        assert resp.status_code == 401

    def test_me_returns_role(self, api_client: APIClient):
        user = make_user(role="SCRUM_MASTER")
        api_client.force_authenticate(user=user)
        resp = api_client.get("/api/v1/auth/me/")
        assert resp.status_code == 200
        assert resp.json()["role"] == "SCRUM_MASTER"

    def test_logout(self, api_client: APIClient):
        user = make_user()
        api_client.force_login(user)
        resp = api_client.post("/api/v1/auth/logout/")
        assert resp.status_code == 204
        assert api_client.get("/api/v1/auth/me/").status_code == 401
