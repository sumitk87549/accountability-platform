import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.accounts.models import Role
from apps.mentoring.models import MentorAssignment, MentorProfile
from apps.mentoring.selectors import active_assignment_for, assigned_users_for
from apps.mentoring.services import assign_mentor, end_active_assignment

User = get_user_model()

pytestmark = pytest.mark.django_db


@pytest.fixture
def learner():
    return User.objects.create_user(email="learner@example.com", password="x" * 12)


@pytest.fixture
def mentor():
    user = User.objects.create_user(
        email="mentor@example.com", password="x" * 12, role=Role.SCRUM_MASTER
    )
    MentorProfile.objects.create(user=user)
    return user


@pytest.fixture
def other_mentor():
    user = User.objects.create_user(
        email="mentor2@example.com", password="x" * 12, role=Role.SCRUM_MASTER
    )
    MentorProfile.objects.create(user=user)
    return user


class TestAssignMentor:
    def test_assign_creates_active_assignment(self, learner, mentor):
        assignment = assign_mentor(user=learner, mentor=mentor)
        assert assignment.is_active
        assert active_assignment_for(learner).mentor == mentor

    def test_reassign_closes_old_and_opens_new(self, learner, mentor, other_mentor):
        first = assign_mentor(user=learner, mentor=mentor)
        second = assign_mentor(user=learner, mentor=other_mentor, reason="switch")

        first.refresh_from_db()
        assert first.ended_at is not None
        assert second.is_active
        assert active_assignment_for(learner).mentor == other_mentor
        # History preserved: two rows total
        assert MentorAssignment.objects.filter(user=learner).count() == 2

    def test_only_one_active_assignment_per_user(self, learner, mentor, other_mentor):
        assign_mentor(user=learner, mentor=mentor)
        # Bypass the service to prove the DB constraint itself
        with pytest.raises(IntegrityError), transaction.atomic():
            MentorAssignment.objects.create(user=learner, mentor=other_mentor)

    def test_non_mentor_role_rejected(self, learner):
        admin = User.objects.create_user(
            email="admin@example.com", password="x" * 12, role=Role.ADMIN
        )
        with pytest.raises(ValidationError):
            assign_mentor(user=learner, mentor=admin)

    def test_mentor_without_profile_rejected(self, learner):
        bare = User.objects.create_user(
            email="bare@example.com", password="x" * 12, role=Role.SCRUM_MASTER
        )
        with pytest.raises(ValidationError):
            assign_mentor(user=learner, mentor=bare)

    def test_self_assignment_rejected(self, mentor):
        with pytest.raises(ValidationError):
            assign_mentor(user=mentor, mentor=mentor)

    def test_end_active_assignment(self, learner, mentor):
        assign_mentor(user=learner, mentor=mentor)
        assert end_active_assignment(user=learner) is True
        assert active_assignment_for(learner) is None
        assert end_active_assignment(user=learner) is False


class TestSelectors:
    def test_assigned_users_for_scopes_correctly(self, learner, mentor, other_mentor):
        other_user = User.objects.create_user(
            email="other@example.com", password="x" * 12
        )
        assign_mentor(user=learner, mentor=mentor)
        assign_mentor(user=other_user, mentor=other_mentor)

        assert list(assigned_users_for(mentor)) == [learner]
        assert list(assigned_users_for(other_mentor)) == [other_user]

    def test_ended_assignment_not_visible(self, learner, mentor, other_mentor):
        assign_mentor(user=learner, mentor=mentor)
        assign_mentor(user=learner, mentor=other_mentor)
        assert list(assigned_users_for(mentor)) == []
        assert list(assigned_users_for(other_mentor)) == [learner]


class TestCreateScrumMaster:
    def test_creates_user_with_profile_and_temp_password(self):
        from apps.mentoring.services import create_scrum_master

        user, temp_password = create_scrum_master(
            email="newmentor@example.com", first_name="New"
        )
        assert user.role == Role.SCRUM_MASTER
        assert user.first_name == "New"
        assert MentorProfile.objects.filter(user=user).exists()
        assert user.check_password(temp_password)
        assert temp_password != user.password

    def test_non_user_target_rejected(self, mentor):
        admin = User.objects.create_user(
            email="admin2@example.com", password="x" * 12, role=Role.ADMIN
        )
        with pytest.raises(ValidationError):
            assign_mentor(user=admin, mentor=mentor)
