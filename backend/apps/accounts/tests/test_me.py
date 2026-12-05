"""Tests for the learner-facing `mentor` brief on /auth/me/."""

import pytest
from django.contrib.auth import get_user_model

from apps.mentoring.models import MentorProfile
from apps.mentoring.services import assign_mentor

User = get_user_model()

pytestmark = pytest.mark.django_db

ME = "/api/v1/auth/me/"


def make_user(email, role="USER", **kwargs):
    return User.objects.create_user(email=email, password="x" * 12, role=role, **kwargs)


def make_mentor(email="mentor@ex.com", first_name="Mia", last_name="Mentor"):
    user = make_user(email, role="SCRUM_MASTER", first_name=first_name, last_name=last_name)
    MentorProfile.objects.create(user=user)
    return user


class TestMeMentor:
    def test_no_assignment_returns_null(self, api_client):
        user = make_user("learner@ex.com")
        api_client.force_authenticate(user)
        res = api_client.get(ME)
        assert res.status_code == 200
        assert res.data["mentor"] is None

    def test_active_assignment_returns_mentor_brief(self, api_client):
        mentor = make_mentor()
        learner = make_user("learner@ex.com")
        assign_mentor(user=learner, mentor=mentor)
        api_client.force_authenticate(learner)
        res = api_client.get(ME)
        assert res.status_code == 200
        mentor_data = res.data["mentor"]
        assert mentor_data["id"] == str(mentor.id) or mentor_data["id"] == mentor.id
        assert mentor_data["name"] == "Mia Mentor"
        assert mentor_data["email"] == "mentor@ex.com"
        assert mentor_data["assigned_at"] is not None

    def test_reassignment_reflects_new_mentor(self, api_client):
        mentor1 = make_mentor("m1@ex.com")
        mentor2 = make_mentor("m2@ex.com", first_name="Max")
        learner = make_user("learner@ex.com")
        assign_mentor(user=learner, mentor=mentor1)
        assign_mentor(user=learner, mentor=mentor2)
        api_client.force_authenticate(learner)
        res = api_client.get(ME)
        assert res.data["mentor"]["email"] == "m2@ex.com"
        assert res.data["mentor"]["name"] == "Max Mentor"

    def test_ended_assignment_returns_null(self, api_client):
        from apps.mentoring.services import end_active_assignment

        mentor = make_mentor()
        learner = make_user("learner@ex.com")
        assign_mentor(user=learner, mentor=mentor)
        end_active_assignment(user=learner)
        api_client.force_authenticate(learner)
        res = api_client.get(ME)
        assert res.data["mentor"] is None

    def test_scrum_master_has_no_mentor(self, api_client):
        mentor = make_mentor()
        api_client.force_authenticate(mentor)
        res = api_client.get(ME)
        assert res.status_code == 200
        assert res.data["mentor"] is None

    def test_mentor_brief_does_not_expose_notes(self, api_client):
        """Private follow-up notes must never appear on /auth/me/."""
        from apps.mentoring.models import FollowUpNote

        mentor = make_mentor()
        learner = make_user("learner@ex.com")
        assign_mentor(user=learner, mentor=mentor)
        FollowUpNote.objects.create(
            user=learner, author=mentor, note="private coaching note"
        )
        api_client.force_authenticate(learner)
        res = api_client.get(ME)
        assert "private coaching note" not in str(res.data)
        assert set(res.data["mentor"].keys()) == {
            "id",
            "name",
            "email",
            "assigned_at",
        }
