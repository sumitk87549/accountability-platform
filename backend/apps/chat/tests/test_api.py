"""API tests for the chat conversations endpoint."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role
from apps.chat.models import Conversation, Message

User = get_user_model()

pytestmark = pytest.mark.django_db


@pytest.fixture
def learner():
    return User.objects.create_user(
        email="chat-learner@ex.com", password="x" * 12, role=Role.USER
    )


@pytest.fixture
def mentor():
    user = User.objects.create_user(
        email="chat-mentor@ex.com", password="x" * 12, role=Role.SCRUM_MASTER
    )
    from apps.mentoring.models import MentorProfile

    MentorProfile.objects.create(user=user)
    return user


@pytest.fixture
def other_mentor():
    user = User.objects.create_user(
        email="chat-mentor2@ex.com", password="x" * 12, role=Role.SCRUM_MASTER
    )
    from apps.mentoring.models import MentorProfile

    MentorProfile.objects.create(user=user)
    return user


@pytest.fixture
def unassigned_user():
    return User.objects.create_user(
        email="chat-unassigned@ex.com", password="x" * 12, role=Role.USER
    )


class TestConversationListAPI:
    def test_authenticated_learner_receives_200(self, api_client, learner, mentor):
        """Learner with an active assignment can list conversations."""
        from apps.mentoring.services import assign_mentor

        assign_mentor(user=learner, mentor=mentor)

        api_client.force_authenticate(learner)
        res = api_client.get("/api/v1/chat/conversations/")
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "results" in data
        assert len(data["results"]) == 1
        assert data["results"][0]["learner_email"] == learner.email
        assert data["results"][0]["pace_partner_email"] == mentor.email

    def test_authenticated_pace_partner_receives_200(
        self, api_client, learner, mentor
    ):
        """Pace partner with an active assignment can list conversations."""
        from apps.mentoring.services import assign_mentor

        assign_mentor(user=learner, mentor=mentor)

        api_client.force_authenticate(mentor)
        res = api_client.get("/api/v1/chat/conversations/")
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "results" in data
        assert len(data["results"]) == 1

    def test_empty_conversation_list_returns_valid_paginated_response(
        self, api_client, learner
    ):
        """A learner with no conversations gets an empty results list, not 500."""
        api_client.force_authenticate(learner)
        res = api_client.get("/api/v1/chat/conversations/")
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "results" in data
        assert data["results"] == []

    def test_conversation_serialization_returns_expected_fields(
        self, api_client, learner, mentor
    ):
        """Each conversation row includes the expected serializer fields."""
        from apps.mentoring.services import assign_mentor

        assign_mentor(user=learner, mentor=mentor)

        api_client.force_authenticate(learner)
        res = api_client.get("/api/v1/chat/conversations/")
        assert res.status_code == status.HTTP_200_OK
        conv = res.json()["results"][0]
        expected_fields = {
            "id",
            "started_at",
            "ended_at",
            "user_last_read_at",
            "pace_partner_last_read_at",
            "learner_email",
            "pace_partner_email",
            "learner_name",
            "pace_partner_name",
        }
        assert set(conv.keys()) == expected_fields
        assert conv["learner_email"] == learner.email
        assert conv["pace_partner_email"] == mentor.email

    def test_unassigned_learner_receives_empty_list(
        self, api_client, unassigned_user
    ):
        """A learner with no active assignment gets an empty list, not 500."""
        api_client.force_authenticate(unassigned_user)
        res = api_client.get("/api/v1/chat/conversations/")
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["results"] == []

    def test_pace_partner_sees_only_assigned_conversations(
        self, api_client, learner, mentor, other_mentor
    ):
        """A pace partner sees only conversations for their own assigned learners."""
        from apps.mentoring.services import assign_mentor

        assign_mentor(user=learner, mentor=mentor)

        # Create another learner assigned to other_mentor
        other_learner = User.objects.create_user(
            email="chat-other-learner@ex.com", password="x" * 12, role=Role.USER
        )
        assign_mentor(user=other_learner, mentor=other_mentor)

        api_client.force_authenticate(mentor)
        res = api_client.get("/api/v1/chat/conversations/")
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert len(data["results"]) == 1
        assert data["results"][0]["learner_email"] == learner.email
        assert data["results"][0]["pace_partner_email"] == mentor.email

    def test_anonymous_user_rejected(self, api_client):
        """Anonymous requests to conversations return 401."""
        res = api_client.get("/api/v1/chat/conversations/")
        assert res.status_code == status.HTTP_401_UNAUTHORIZED
